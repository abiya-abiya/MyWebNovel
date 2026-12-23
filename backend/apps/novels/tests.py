from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.accounts.models import Profile, User
from apps.accounts.tokens import start_login
from apps.novels.models import Edition, EditionTranslator, Genre, Language, Novel, NovelAuthor

State = Edition.State


class NovelTestCase(TestCase):
    def setUp(self):
        cache.clear()  # Request limits are counted in the cache.
        self.ali = self.make_user("ali")
        self.vali = self.make_user("vali")
        self.admin = self.make_user("admin", is_staff=True)
        self.writer = Profile.objects.create(display_name="Jin Yong")
        self.novel = Novel.objects.create(
            original_title="射鵰", slug="condor", original_language=self.lang("zh"), created_by=self.ali
        )
        NovelAuthor.objects.create(novel=self.novel, profile=self.writer)
        self.uz = self.make_edition("uz", self.ali)

    def make_user(self, name, **extra):
        return User.objects.create_user(f"{name}@example.com", name, is_email_verified=True, **extra)

    def lang(self, code):
        return Language.objects.get(code=code)

    def make_edition(self, code, owner, state=State.DRAFT):
        edition = Edition.objects.create(
            novel=self.novel, language=self.lang(code), title=f"Title {code}", owner=owner, state=state,
            rights_basis="permission",
        )  # fmt: skip
        EditionTranslator.objects.create(edition=edition, profile=owner.profile)
        return edition

    def publish(self, edition):
        edition.state = State.PUBLISHED
        edition.save()

    def call(self, method, path, data=None, user=None):
        headers = {"Authorization": f"Bearer {start_login(user).access}"} if user else {}
        extra = {} if method == "get" else {"content_type": "application/json"}
        return getattr(self.client, method)(f"/api/v1/{path}", data, headers=headers, **extra)

    def assertError(self, response, status, code, field=None):
        self.assertEqual(response.status_code, status, response.content)
        body = response.json()
        self.assertEqual(body["fields"][field] if field else body["code"], [code] if field else code)


class PublicTests(NovelTestCase):
    def test_draft_is_a_secret_everywhere(self):
        for state in [State.DRAFT, State.PENDING, State.REJECTED, State.HIDDEN]:
            Edition.objects.update(state=state)
            for user in [None, self.vali]:
                with self.subTest(state=state, user=user):
                    self.assertEqual(self.call("get", "novels/condor", user=user).status_code, 404)
                    self.assertEqual(self.call("get", "novels/condor/uz", user=user).status_code, 404)
                    for role, slug in [("author", "jin-yong"), ("translator", "ali")]:
                        works = self.call("get", f"profiles/{slug}/works?role={role}", user=user)
                        self.assertEqual(works.json()["results"], [])

    def test_draft_does_not_show_next_to_a_published_edition(self):
        self.publish(self.uz)
        self.make_edition("en", self.vali)
        expected = [{"language": {"code": "uz", "name": "Oʻzbekcha"}, "title": "Title uz"}]
        for user in [None, self.ali, self.vali, self.admin]:
            with self.subTest(user=user):
                self.assertEqual(self.call("get", "novels/condor", user=user).json()["editions"], expected)
        works = self.call("get", "profiles/jin-yong/works").json()["results"]
        self.assertEqual(works, [{"slug": "condor", "original_title": "射鵰", "cover": "", "editions": expected}])
        self.assertEqual(self.call("get", "profiles/vali/works?role=translator").json()["count"], 0)
        self.assertEqual(self.call("get", "novels/condor/en").status_code, 404)

    def test_guest_reads_a_published_novel(self):
        self.publish(self.uz)
        novel = self.call("get", "novels/condor").json()
        self.assertEqual(novel["authors"], [{"slug": "jin-yong", "display_name": "Jin Yong"}])
        self.assertEqual(novel["original_language"], {"code": "zh", "name": "中文"})
        self.assertEqual(
            self.call("get", "novels/condor/uz").json(),
            {
                "id": self.uz.pk,
                "language": {"code": "uz", "name": "Oʻzbekcha"},
                "title": "Title uz",
                "synopsis": "",
                "translators": [{"slug": "ali", "display_name": "ali"}],
            },
        )

    def test_works_show_each_novel_once_and_only_my_translations(self):
        self.publish(self.uz)
        self.publish(self.make_edition("en", self.vali))
        works = self.call("get", "profiles/jin-yong/works?role=author").json()
        self.assertEqual(works["count"], 1)
        self.assertEqual([e["language"]["code"] for e in works["results"][0]["editions"]], ["uz", "en"])
        works = self.call("get", "profiles/vali/works?role=translator").json()["results"]
        self.assertEqual([e["language"]["code"] for e in works[0]["editions"]], ["en"])
        self.assertError(self.call("get", "profiles/vali/works?role=boss"), 400, "invalid_choice", "role")
        self.assertEqual(self.call("get", "profiles/nobody/works").status_code, 404)

    def test_works_have_pages(self):
        for number in range(21):
            novel = Novel.objects.create(original_title=f"N{number}", original_language=self.lang("en"))
            NovelAuthor.objects.create(novel=novel, profile=self.writer)
            Edition.objects.create(
                novel=novel, language=self.lang("en"), title="T", owner=self.ali, state="published",
                rights_basis="own_work",
            )  # fmt: skip
        first, second = (self.call("get", f"profiles/jin-yong/works?page={page}").json() for page in [1, 2])
        self.assertEqual((first["count"], len(first["results"]), len(second["results"])), (21, 20, 1))

    def test_lists_for_filters(self):
        languages = self.call("get", "languages").json()
        self.assertEqual([row["code"] for row in languages if row["is_active"]], ["uz", "en", "ru"])
        self.assertEqual(len(self.call("get", "genres").json()), 10)


class CreateTests(NovelTestCase):
    def setUp(self):
        super().setUp()
        self.data = {
            "original_title": "Oʻtkan kunlar", "original_language": "uz", "genres": ["drama", "historical"],
            "authors": ["jin-yong", "vali"], "language": "uz", "title": "Oʻtkan kunlar",
        }  # fmt: skip

    def test_create_novel_with_first_edition(self):
        response = self.call("post", "novels", self.data, self.ali)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual((response.json()["novel"], response.json()["state"]), ("otkan-kunlar", "draft"))
        novel = self.call("get", "novels/otkan-kunlar", user=self.ali).json()
        self.assertEqual([row["slug"] for row in novel["authors"]], ["jin-yong", "vali"])
        self.assertEqual({row["slug"] for row in novel["genres"]}, {"drama", "historical"})
        self.assertEqual(self.call("get", "novels/otkan-kunlar", user=self.vali).status_code, 404)

    def test_chinese_novel_gets_its_address_from_the_translated_title(self):
        data = {**self.data, "original_title": "射鵰", "original_language": "zh", "title": "Burgut"}
        self.assertEqual(self.call("post", "novels", data, self.ali).json()["novel"], "burgut")

    def test_cannot_publish_yourself_or_write_for_another_person(self):
        extra = {
            "state": "published", "rejection_reason": "Mine", "published_at": "2026-01-01T00:00:00Z",
            "owner": self.vali.pk, "created_by": self.vali.pk, "slug": "mine", "rights_proof": "a.pdf",
        }  # fmt: skip
        self.assertEqual(self.call("post", "novels", {**self.data, **extra}, self.ali).status_code, 201)
        edition = Edition.objects.get(novel__slug="otkan-kunlar")
        self.assertEqual((edition.state, edition.rights_basis, edition.published_at), ("draft", "not_confirmed", None))
        self.assertEqual((edition.rejection_reason, edition.rights_proof.name), ("", ""))
        self.assertEqual((edition.owner, edition.novel.created_by), (self.ali, self.ali))
        self.call("patch", f"editions/{edition.pk}", extra, self.ali)
        edition.refresh_from_db()
        self.assertEqual((edition.state, edition.published_at, edition.owner), ("draft", None, self.ali))
        self.assertEqual((edition.rejection_reason, edition.rights_proof.name), ("", ""))

    def test_wrong_data_is_refused_with_codes(self):
        cases = [
            ("authors", [], "empty"),
            ("authors", ["nobody"], "does_not_exist"),
            ("authors", ["vali", "vali"], "unique"),
            ("authors", ["vali"] * 21, "max_length"),
            ("genres", ["cooking"], "does_not_exist"),
            ("language", "zh", "does_not_exist"),
            ("language", "\0", "invalid"),
            ("language", ["uz"], "invalid"),
            ("authors", "vali", "not_a_list"),
            ("authors", 5, "not_a_list"),
            ("original_language", "xx", "does_not_exist"),
            ("original_url", "javascript:alert(1)", "invalid"),
            ("title", "", "blank"),
        ]
        for field, value, code in cases:
            with self.subTest(field=field, value=value):
                self.assertError(self.call("post", "novels", {**self.data, field: value}, self.ali), 400, code, field)
        self.assertEqual(Novel.objects.count(), 1)

    def test_guests_and_unverified_users_cannot_create(self):
        User.objects.filter(pk=self.vali.pk).update(is_email_verified=False)
        self.publish(self.uz)
        for path in ["novels", "novels/condor/editions"]:
            with self.subTest(path=path):
                self.assertError(self.call("post", path, self.data), 401, "not_authenticated")
                self.assertError(self.call("post", path, self.data, self.vali), 403, "email_not_verified")

    def test_add_a_translation(self):
        data = {"language": "en", "title": "Condor", "translators": ["vali"]}
        # The novel is not public yet, so for Vali it does not exist.
        self.assertEqual(self.call("post", "novels/condor/editions", data, self.vali).status_code, 404)
        self.publish(self.uz)
        response = self.call("post", "novels/condor/editions", data, self.vali)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["translators"], [{"slug": "vali", "display_name": "vali"}])
        taken = self.call("post", "novels/condor/editions", {**data, "language": "uz"}, self.vali)
        self.assertError(taken, 409, "language_published")


class ManageTests(NovelTestCase):
    def test_others_cannot_see_change_or_delete_an_edition(self):
        for state in [State.DRAFT, State.PUBLISHED]:
            Edition.objects.update(state=state)
            for method in ["get", "patch", "delete"]:
                with self.subTest(state=state, method=method):
                    path = f"editions/{self.uz.pk}"
                    self.assertEqual(self.call(method, path, {"title": "Mine"}, self.vali).status_code, 404)
                    self.assertEqual(self.call(method, path, {"title": "Mine"}).status_code, 401)
        self.assertEqual(Edition.objects.get().title, "Title uz")

    def test_my_editions(self):
        self.make_edition("en", self.vali)
        titles = [row["title"] for row in self.call("get", "me/editions", user=self.ali).json()]
        self.assertEqual(titles, ["Title uz"])
        self.assertEqual(self.call("get", "me/editions").status_code, 401)

    def test_owner_edits_but_credits_are_locked_after_sending(self):
        path = f"editions/{self.uz.pk}"
        response = self.call("patch", path, {"title": "New", "translators": ["vali", "ali"]}, self.ali)
        self.assertEqual(response.json()["title"], "New")
        self.assertEqual([row["slug"] for row in response.json()["translators"]], ["vali", "ali"])
        # The last draft was published before, and an admin moved it back.
        for state in [State.PENDING, State.PUBLISHED, State.HIDDEN, State.DRAFT]:
            self.uz.state = state
            self.uz.save(update_fields=["state", "published_at"])
            with self.subTest(state=state):
                refused = self.call("patch", path, {"title": "No", "translators": ["ali"]}, self.ali)
                self.assertError(refused, 400, "locked", "translators")
                refused = self.call("patch", "novels/condor", {"authors": ["ali"]}, self.ali)
                self.assertError(refused, 400, "locked", "authors")
        self.assertEqual(self.call("patch", path, {"title": "Newer"}, self.ali).json()["title"], "Newer")
        self.assertEqual(self.call("patch", path, {"translators": []}, self.admin).json()["translators"], [])

    def test_only_the_creator_changes_a_novel(self):
        data = {"status": "completed", "genres": ["fantasy"], "authors": ["ali"], "slug": "x", "created_by": 1}
        self.assertEqual(self.call("patch", "novels/condor", data).status_code, 401)
        self.assertEqual(self.call("patch", "novels/condor", data, self.vali).status_code, 404)
        novel = self.call("patch", "novels/condor", data, self.ali).json()
        self.assertEqual((novel["slug"], novel["status"], novel["authors"][0]["slug"]), ("condor", "completed", "ali"))
        self.publish(self.uz)
        self.assertEqual(self.call("patch", "novels/condor", data, self.vali).status_code, 403)
        self.assertEqual(self.call("patch", "novels/condor", {"authors": ["vali"]}, self.admin).status_code, 200)

    def test_delete_only_before_first_publication(self):
        self.publish(self.uz)
        for state in [State.PUBLISHED, State.HIDDEN]:
            Edition.objects.update(state=state)
            self.assertError(self.call("delete", f"editions/{self.uz.pk}", user=self.ali), 403, "already_published")
        draft = self.make_edition("en", self.vali)
        self.assertEqual(self.call("delete", f"editions/{draft.pk}", user=self.vali).status_code, 204)
        self.assertTrue(Novel.objects.filter(slug="condor").exists())

    def test_deleting_the_last_edition_deletes_the_novel(self):
        self.assertEqual(self.call("delete", f"editions/{self.uz.pk}", user=self.ali).status_code, 204)
        self.assertFalse(Novel.objects.exists())
        self.assertTrue(Profile.objects.filter(slug="jin-yong").exists())


class RulesTests(NovelTestCase):
    def test_database_refuses_unconfirmed_rights_and_a_second_published_edition(self):
        self.publish(self.uz)
        second = self.make_edition("uz", self.vali)
        for wrong in [
            lambda: self.publish(second),
            lambda: Edition.objects.filter(pk=self.uz.pk).update(rights_basis="not_confirmed"),
        ]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                wrong()

    def test_admin_form_cannot_change_the_state_and_shows_clear_errors(self):
        self.admin.is_superuser = True
        self.admin.save()
        self.client.force_login(self.admin)
        url = f"/admin/novels/edition/{self.uz.pk}/change/"
        form = {
            "novel": self.novel.pk, "language": self.uz.language_id, "title": "T", "owner": self.ali.pk,
            "state": "published", "rights_basis": "permission",
            "translators-TOTAL_FORMS": 0, "translators-INITIAL_FORMS": 0,
        }  # fmt: skip
        self.assertEqual(self.client.post(url, form).status_code, 302)
        self.uz.refresh_from_db()
        self.assertEqual((self.uz.title, self.uz.state, self.uz.published_at), ("T", "draft", None))

        self.publish(self.uz)
        self.publish(self.make_edition("en", self.vali))
        wrong = self.client.post(url, {**form, "rights_basis": "not_confirmed"})
        self.assertContains(wrong, "Choose a rights basis first")
        wrong = self.client.post(url, {**form, "language": self.lang("en").pk})
        self.assertContains(wrong, "already has a published edition")

    def test_admin_pages_open(self):
        self.admin.is_superuser = True
        self.admin.save()
        self.client.force_login(self.admin)
        rows = [("accounts/profile", self.writer), ("novels/novel", self.novel), ("novels/edition", self.uz)]
        rows += [("novels/genre", Genre.objects.first()), ("novels/language", self.lang("uz"))]
        for name, row in rows:
            for page in ["", "add/", f"{row.pk}/change/"]:
                with self.subTest(name=name, page=page):
                    self.assertEqual(self.client.get(f"/admin/{name}/{page}").status_code, 200)
