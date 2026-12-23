import secrets
from importlib import import_module

from django.apps import apps
from django.core import mail
from django.test import TestCase

from apps.accounts.models import Profile, User
from apps.accounts.test_api import PASSWORD, ApiTestCase
from apps.core.slugs import free_slug


class ProfileCreationTests(TestCase):
    def test_every_way_to_make_a_user_makes_a_profile(self):
        User.objects.create_user("ali@example.com", "Ali_1", PASSWORD)
        admin = User.objects.create_superuser("admin@example.com", "admin", PASSWORD)
        self.client.force_login(admin)
        form = {"email": "vali@example.com", "username": "vali", "usable_password": "true"}
        self.client.post("/admin/accounts/user/add/", {**form, "password1": PASSWORD, "password2": PASSWORD})
        self.assertEqual(set(Profile.objects.values_list("slug", flat=True)), {"ali_1", "admin", "vali"})

    def test_saving_a_user_again_changes_nothing(self):
        user = User.objects.create_user("ali@example.com", "ali", PASSWORD)
        user.save()
        self.assertEqual(Profile.objects.count(), 1)

    def test_migration_gives_old_users_a_profile(self):
        user = User.objects.create_user("ali@example.com", "ali", PASSWORD)
        Profile.objects.all().delete()
        import_module("apps.accounts.migrations.0004_profiles_for_old_users").make_profiles(apps, None)
        self.assertEqual(Profile.objects.get().user, user)

    def test_deleting_a_user_keeps_the_profile(self):
        User.objects.create_user("ali@example.com", "ali", PASSWORD).delete()
        self.assertIsNone(Profile.objects.get(slug="ali").user)

    def test_slugs(self):
        cases = [("Oʻtkir Hoshimov", "otkir-hoshimov"), ("Лев Толстой", "lev-tolstoy"), ("Ғафур Ғулом", "gafur-gulom")]
        for name, slug in cases:
            with self.subTest(name=name):
                self.assertEqual(free_slug(Profile, name), slug)
        self.assertRegex(free_slug(Profile, "金庸"), r"^profile-[0-9a-f]{8}$")
        Profile.objects.create(display_name="Lev Tolstoy")
        self.assertRegex(free_slug(Profile, "Лев Толстой"), r"^lev-tolstoy-[0-9a-f]{8}$")


class ProfileApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.access = self.login().json()["access"]

    def verify(self):
        User.objects.update(is_email_verified=True)

    def patch(self, path, data, access=None):
        headers = {"Authorization": f"Bearer {access}"} if access else {}
        return self.client.patch(f"/api/v1/{path}", data, content_type="application/json", headers=headers)

    def test_page_shows_nothing_private(self):
        response = self.client.get("/api/v1/profiles/ali")
        self.assertEqual(response.json(), {"slug": "ali", "display_name": "ali", "bio": "", "avatar": ""})
        self.assertEqual(self.client.get("/api/v1/profiles/nobody").status_code, 404)

    def test_change_my_profile_but_not_my_address(self):
        response = self.patch("me/profile", {"display_name": "Ali Valiyev", "slug": "admin", "user": 99}, self.access)
        self.assertEqual(response.json(), {"slug": "ali", "display_name": "Ali Valiyev", "bio": "", "avatar": ""})
        self.assertEqual(self.patch("me/profile", {"display_name": "x"}).status_code, 401)
        self.assertError(self.patch("me/profile", {"display_name": " "}, self.access), 400, "display_name", "blank")

    def test_only_verified_users_add_a_person(self):
        data = {"display_name": "Abdulla Qodiriy", "user": self.user.pk, "slug": "my-slug"}
        self.assertEqual(self.post("profiles", data).status_code, 401)
        refused = self.post("profiles", data, self.access)
        self.assertEqual((refused.status_code, refused.json()["code"]), (403, "email_not_verified"))
        self.verify()
        self.assertEqual(self.post("profiles", data, self.access).json()["slug"], "abdulla-qodiriy")
        profile = Profile.objects.get(slug="abdulla-qodiriy")
        self.assertIsNone(profile.user)
        self.assertEqual(profile.created_by, self.user)

    def test_a_taken_page_address_does_not_block_registration(self):
        Profile.objects.create(display_name="Vali")
        data = {"email": "vali@example.com", "username": "vali", "password": secrets.token_urlsafe(16)}
        self.assertEqual(self.post("auth/register", data).status_code, 201)
        self.assertEqual(len(mail.outbox), 1)

    def test_search(self):
        Profile.objects.create(display_name="Oʻtkir Hoshimov")

        def names(search):
            response = self.client.get("/api/v1/profiles", {"search": search})
            self.assertEqual(response.status_code, 200)
            return [row["display_name"] for row in response.json()["results"]]

        for search in ["oʻtkir", "O'tkir", "hoshim", "Ўткир"]:
            with self.subTest(search=search):
                self.assertEqual(names(search), ["Oʻtkir Hoshimov"])
        for search in ["", " ", "\0", "nobody"]:
            with self.subTest(search=search):
                self.assertEqual(names(search), [])

    def test_too_many_new_people_are_stopped(self):
        self.verify()
        codes = [self.post("profiles", {"display_name": "A"}, self.access).status_code for _ in range(31)]
        self.assertEqual((codes[29], codes[30]), (201, 429))
        self.assertEqual(self.client.get("/api/v1/profiles?search=a").status_code, 200)
