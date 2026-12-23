from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.core import mail
from django.core.files.storage import InMemoryStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart

from apps.accounts.models import User
from apps.accounts.tokens import start_login
from apps.novels.models import Chapter, Edition, Paragraph
from apps.novels.proofs import MAX_SIZE
from apps.novels.tests import NovelTestCase

State = Edition.State
PDF, PNG = b"%PDF-1.7 proof", b"\x89PNG\r\n\x1a\n proof"


class ReviewTestCase(NovelTestCase):
    def setUp(self):
        super().setUp()
        self.files = InMemoryStorage()
        change = patch.object(Edition._meta.get_field("rights_proof"), "storage", self.files)
        change.start()
        self.addCleanup(change.stop)
        self.boss = self.make_user("boss", is_staff=True, is_superuser=True)
        self.path = f"editions/{self.uz.pk}"
        self.make_ready(self.uz)

    def make_ready(self, edition):
        edition.rights_basis = "own_work"
        edition.save()
        chapter = Chapter.objects.create(edition=edition, number=1)
        Paragraph.objects.create(chapter=chapter, position=0, text="Once <b>upon</b> a time")

    def set(self, **values):
        Edition.objects.filter(pk=self.uz.pk).update(**values)

    def state(self):
        self.uz.refresh_from_db()
        return self.uz.state

    def submit(self, user=None):
        return self.call("post", f"{self.path}/submit", user=user or self.ali)

    def upload(self, content=PDF, name="proof.pdf", user=None):
        return self.send_form({"rights_proof": SimpleUploadedFile(name, content)}, user or self.ali)

    def send_form(self, data, user):
        headers = {"Authorization": f"Bearer {start_login(user).access}"}
        body = encode_multipart(BOUNDARY, data)
        return self.client.put(
            f"/api/v1/{self.path}/proof", body, content_type=MULTIPART_CONTENT, headers=headers
        )

    def decide(self, decision, reason="", edition=None, user=None):
        self.client.force_login(user or self.boss)
        url = f"/admin/novels/edition/{(edition or self.uz).pk}/review/"
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(url, {"decision": decision, "reason": reason}, follow=True)


class StateTests(ReviewTestCase):
    def test_only_the_moves_of_the_table_work(self):
        """The table is in docs/02, section 3. Every other pair must change nothing."""
        owner = {("draft", "pending"), ("rejected", "pending")}
        admin = {
            ("pending", "published"), ("pending", "rejected"), ("published", "hidden"), ("hidden", "published"),
        }  # fmt: skip
        for old in State.values:
            with self.subTest(old=old, who="owner"):
                self.set(state=old)
                response = self.submit()
                if (old, "pending") in owner:
                    self.assertEqual((response.status_code, response.json()["state"]), (200, "pending"))
                else:
                    self.assertError(response, 409, "wrong_state")
                    self.assertEqual(self.state(), old)
            for new in [*State.values, "", "boss"]:
                with self.subTest(old=old, new=new, who="admin"):
                    self.set(state=old)
                    self.assertEqual(self.decide(new, "Because").status_code, 200)
                    self.assertEqual(self.state(), new if (old, new) in admin else old)

    def test_the_whole_way(self):
        def is_public():
            return self.call("get", "novels/condor/uz").status_code == 200

        self.assertEqual(self.submit().json()["state"], "pending")
        self.assertFalse(is_public())
        self.assertContains(self.decide("rejected"), "Write a reason")
        self.assertEqual((self.state(), mail.outbox), ("pending", []))

        self.decide("rejected", "Too <short>")
        self.assertFalse(is_public())
        mine = self.call("get", self.path, user=self.ali).json()
        self.assertEqual((mine["state"], mine["rejection_reason"]), ("rejected", "Too <short>"))
        self.assertEqual(mail.outbox[0].to, ["ali@example.com"])
        self.assertIn("Too <short>", mail.outbox[0].body)
        self.assertIn(f"/uz/works/{self.uz.pk}", mail.outbox[0].body)

        self.submit()
        self.decide("published")
        self.assertTrue(is_public())
        self.uz.refresh_from_db()
        self.assertIsNotNone(self.uz.published_at)
        self.assertEqual(self.uz.rejection_reason, "")
        self.assertIn("tasdiqlandi", mail.outbox[1].subject)

        self.decide("hidden")
        self.assertFalse(is_public())
        self.assertError(self.submit(), 409, "wrong_state")
        self.decide("published")
        self.assertTrue(is_public())
        # Only a decision after a review sends an email.
        self.assertEqual(len(mail.outbox), 2)

    def test_not_ready_editions_are_refused(self):
        def text(**values):
            Paragraph.objects.update(**values)

        cases = [
            (lambda: self.set(rights_basis="not_confirmed"), "rights_basis", "not_confirmed"),
            (lambda: self.set(rights_basis="permission"), "rights_proof", "required"),
            (lambda: text(is_removed=True), "chapters", "empty"),
            (lambda: Chapter.objects.update(state="hidden"), "chapters", "empty"),
            (lambda: Paragraph.objects.all().delete(), "chapters", "empty"),
        ]
        for break_it, field, code in cases:
            with self.subTest(field=field, code=code):
                self.set(rights_basis="own_work", state="draft")
                Chapter.objects.update(state="draft")
                text(is_removed=False)
                break_it()
                self.assertError(self.submit(), 400, code, field)
                self.assertEqual(self.state(), "draft")
                # The same when it changed while the edition waited, or was hidden.
                for old in ["pending", "hidden"]:
                    self.set(state=old)
                    self.decide("published")
                    self.assertEqual(self.state(), old)

    def test_one_published_edition_for_each_language(self):
        second = self.make_edition("uz", self.vali)
        self.make_ready(second)
        for edition in [self.uz, second]:
            Edition.objects.filter(pk=edition.pk).update(state="pending")
        self.decide("published")
        page = self.decide("published", edition=second)
        self.assertContains(page, "already has a published edition")
        Edition.objects.filter(pk=second.pk).update(state="draft")
        self.assertError(self.call("post", f"editions/{second.pk}/submit", user=self.vali), 409, "language_published")

    def test_who_may_submit(self):
        self.assertEqual(self.submit(self.vali).status_code, 404)
        self.assertEqual(self.call("post", f"{self.path}/submit").status_code, 401)
        User.objects.filter(pk=self.ali.pk).update(is_email_verified=False)
        self.assertError(self.submit(), 403, "email_not_verified")
        self.assertEqual(self.state(), "draft")

    def test_no_other_request_changes_the_state(self):
        data = {
            "title": "T", "state": "published", "published_at": "2026-01-01T00:00:00Z", "rejection_reason": "x",
            "language": "uz", "original_title": "T", "original_language": "uz", "authors": ["ali"],
        }  # fmt: skip
        self.set(state="pending")
        for method, path in [("patch", self.path), ("patch", "novels/condor"), ("post", f"{self.path}/submit")]:
            self.call(method, path, data, self.ali)
        self.call("post", "novels", data, self.ali)
        self.call("post", "novels/condor/editions", data, self.ali)
        chapter = Chapter.objects.get(edition=self.uz)
        self.assertEqual(self.call("post", f"chapters/{chapter.pk}/publish", data, self.ali).status_code, 200)
        self.assertEqual(self.state(), "pending")
        self.assertFalse(Edition.objects.filter(state="published").exists())
        self.assertFalse(Edition.objects.exclude(published_at=None, rejection_reason="").exists())


class RightsTests(ReviewTestCase):
    def test_owner_sets_the_rights_until_the_edition_is_sent(self):
        response = self.call("patch", self.path, {"rights_basis": "public_domain"}, self.ali)
        self.assertEqual(response.json()["rights_basis"], "public_domain")
        wrong = self.call("patch", self.path, {"rights_basis": "mine"}, self.ali)
        self.assertError(wrong, 400, "invalid_choice", "rights_basis")
        self.assertEqual(self.call("patch", self.path, {"rights_basis": "own_work"}, self.vali).status_code, 404)

        for state in [State.PENDING, State.PUBLISHED, State.HIDDEN]:
            self.uz.refresh_from_db()
            self.uz.state = state
            self.uz.save()
            with self.subTest(state=state):
                refused = self.call("patch", self.path, {"rights_basis": "own_work"}, self.ali)
                self.assertError(refused, 400, "locked", "rights_basis")
                self.assertError(self.upload(), 400, "locked", "non_field_errors")
        self.uz.refresh_from_db()
        self.assertEqual((self.uz.rights_basis, self.uz.rights_proof.name), ("public_domain", ""))

    def test_admin_cannot_break_a_published_edition(self):
        self.publish(self.uz)
        refused = self.call("patch", self.path, {"rights_basis": "not_confirmed"}, self.boss)
        self.assertError(refused, 400, "not_confirmed", "rights_basis")

    def test_readers_never_see_the_rights(self):
        self.upload()
        self.set(rejection_reason="Secret")
        self.publish(Edition.objects.get(pk=self.uz.pk))
        for path in ["novels/condor", "novels/condor/uz", "profiles/ali/works?role=translator"]:
            with self.subTest(path=path):
                answer = self.call("get", path).content.decode()
                for secret in ["rights", "proof", "reject", "Secret", "own_work"]:
                    self.assertNotIn(secret, answer)


class ProofTests(ReviewTestCase):
    def saved(self):
        return self.files.listdir("")[1]

    def test_upload_replace_and_download(self):
        self.set(rights_basis="permission")
        response = self.upload(PDF, "../../evil.html")
        self.assertEqual((response.status_code, response.json()["has_proof"]), (200, True))
        self.assertNotIn("rights_proof", response.json())
        [first] = self.saved()
        self.assertRegex(first, r"^[0-9a-f-]{36}\.pdf$")

        with self.captureOnCommitCallbacks(execute=True):
            self.upload(PNG)
        [second] = self.saved()
        self.assertTrue(second.endswith(".png") and second != first)

        for user in [self.ali, self.admin]:
            file = self.call("get", f"{self.path}/proof", user=user)
            self.assertEqual(b"".join(file.streaming_content), PNG)
            self.assertIn("attachment", file["Content-Disposition"])
        self.assertEqual(self.submit().json()["state"], "pending")

    def test_others_cannot_touch_it(self):
        self.upload()
        self.assertEqual(self.upload(PNG, user=self.vali).status_code, 404)
        self.assertEqual(self.call("get", f"{self.path}/proof", user=self.vali).status_code, 404)
        self.assertEqual(self.call("get", f"{self.path}/proof").status_code, 401)
        self.publish(Edition.objects.get(pk=self.uz.pk))
        self.assertEqual(self.call("get", f"{self.path}/proof", user=self.vali).status_code, 404)
        [name] = self.saved()
        for address in [f"/{name}", f"/private/{name}", f"/media/{name}", f"/static/{name}"]:
            self.assertEqual(self.client.get(address).status_code, 404)

    def test_wrong_files_are_refused(self):
        for content, name, code in [
            (b"<script>alert(1)</script>", "proof.pdf", "file_type"),
            (b" ", "proof.png", "file_type"),
            (PDF + b"x" * MAX_SIZE, "proof.pdf", "file_too_big"),
        ]:
            with self.subTest(code=code):
                self.assertError(self.upload(content, name), 400, code, "rights_proof")
        self.assertEqual(self.upload(PDF.ljust(MAX_SIZE, b"x")).status_code, 200)
        self.assertEqual(self.call("put", f"{self.path}/proof", {}, self.ali).status_code, 415)
        self.assertEqual(self.call("get", f"{self.path}/proof", user=self.ali).status_code, 200)

    def test_no_file(self):
        self.assertEqual(self.call("get", f"{self.path}/proof", user=self.ali).status_code, 404)
        self.assertError(self.send_form({"other": "x"}, self.ali), 400, "required", "rights_proof")

    def test_the_file_goes_away_with_the_edition(self):
        self.upload()
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.call("delete", self.path, user=self.ali).status_code, 204)
        self.assertEqual(self.saved(), [])


class AdminPageTests(ReviewTestCase):
    def setUp(self):
        super().setUp()
        self.upload()
        self.set(state="pending")
        self.url = f"/admin/novels/edition/{self.uz.pk}/"

    def test_only_admins_with_permission_decide(self):
        data = {"decision": "published"}
        self.assertEqual(self.client.post(f"{self.url}review/", data).status_code, 302)  # To the login page.
        for user, status in [(self.ali, 302), (self.admin, 403)]:
            self.client.force_login(user)
            for page in ["review/", "proof/"]:
                with self.subTest(user=user, page=page):
                    self.assertEqual(self.client.get(self.url + page).status_code, status)
                    self.assertEqual(self.client.post(self.url + page, data).status_code, status)
        self.assertEqual(self.state(), "pending")

        self.admin.user_permissions.add(Permission.objects.get(codename="change_edition"))
        self.decide("published", user=User.objects.get(pk=self.admin.pk))
        self.assertEqual(self.state(), "published")

    def test_opening_the_page_changes_nothing(self):
        self.client.force_login(self.boss)
        page = self.client.get(f"{self.url}review/?decision=published")
        self.assertContains(page, "Approve and publish")
        self.assertNotContains(page, "Hide from readers")
        self.assertEqual(self.state(), "pending")
        strict = self.client_class(enforce_csrf_checks=True)
        strict.force_login(self.boss)
        self.assertEqual(strict.post(f"{self.url}review/", {"decision": "published"}).status_code, 403)
        self.assertEqual(self.state(), "pending")

    def test_admin_reads_the_text_and_the_proof(self):
        Paragraph.objects.create(chapter=self.uz.chapters.get(), position=1, text="Removed text", is_removed=True)
        self.client.force_login(self.boss)
        self.assertEqual(b"".join(self.client.get(f"{self.url}proof/").streaming_content), PDF)
        page = self.client.get(f"/admin/novels/chapter/{self.uz.chapters.get().pk}/change/")
        self.assertContains(page, "Once &lt;b&gt;upon&lt;/b&gt; a time")
        self.assertNotContains(page, "Removed text")

    def test_a_deleted_edition_shows_a_message(self):
        self.client.force_login(self.boss)
        self.uz.delete()
        for page in ["review/", "proof/"]:
            self.assertContains(self.client.get(self.url + page, follow=True), "Perhaps it was deleted?")
        self.assertEqual(self.client.post(f"{self.url}review/", {"decision": "published"}).status_code, 302)
