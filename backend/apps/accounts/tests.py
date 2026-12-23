import secrets

from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.accounts.models import User

PASSWORD = secrets.token_urlsafe(16)


class UserModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("Ali@Example.com", "ali", PASSWORD)

    def test_new_user_is_ordinary_and_unverified(self):
        self.assertEqual(self.user.email, "ali@example.com")
        self.assertEqual(self.user.site_language, "uz")
        self.assertFalse(self.user.is_email_verified)
        self.assertFalse(self.user.is_staff)
        self.assertNotIn(PASSWORD, self.user.password)

    def test_login_ignores_letter_case_in_email(self):
        user = authenticate(username="ALI@example.com", password=PASSWORD)
        self.assertEqual(user, self.user)

    def test_same_email_or_username_in_other_case_is_refused(self):
        for email, username in [("ALI@EXAMPLE.COM", "vali"), ("vali@example.com", "ALI")]:
            with self.subTest(email=email), self.assertRaises(IntegrityError), transaction.atomic():
                User.objects.create_user(email, username, PASSWORD)

    def test_admin_pages_open(self):
        admin = User.objects.create_superuser("admin@example.com", "admin", PASSWORD)
        self.client.force_login(admin)
        for url in [
            "/admin/accounts/user/",
            "/admin/accounts/user/add/",
            f"/admin/accounts/user/{self.user.pk}/change/",
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
