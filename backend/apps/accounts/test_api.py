import re
import secrets
from datetime import timedelta
from unittest.mock import patch

import jwt
from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import RefreshToken, User
from apps.accounts.tasks import send_email

# Made new for each run, so there is no password in the code.
PASSWORD = secrets.token_urlsafe(16)
NEW_PASSWORD = secrets.token_urlsafe(16)


class ApiTestCase(TestCase):
    def setUp(self):
        cache.clear()  # Request limits are counted in the cache.
        self.user = User.objects.create_user("ali@example.com", "ali", PASSWORD)

    def post(self, path, data=None, access=None, client=None):
        headers = {"Authorization": f"Bearer {access}"} if access else {}
        return (client or self.client).post(
            f"/api/v1/{path}", data or {}, content_type="application/json", headers=headers
        )

    def me(self, access):
        return self.client.get("/api/v1/me", headers={"Authorization": f"Bearer {access}"})

    def login(self, password=PASSWORD, email="ali@example.com", client=None):
        return self.post("auth/login", {"email": email, "password": password}, client=client)

    def cookie(self):
        return self.client.cookies["refresh_token"].value

    def token_from_email(self, index=-1):
        return re.search(r"#(\S+)", mail.outbox[index].body).group(1)

    def assertError(self, response, status, field=None, code=None):
        self.assertEqual(response.status_code, status, response.content)
        if field:
            self.assertIn(code, response.json()["fields"][field])


class RegisterTests(ApiTestCase):
    data = {"email": "Vali@Example.com", "username": "vali_1", "password": PASSWORD, "site_language": "ru"}

    def test_register_logs_in_and_sends_email_in_the_site_language(self):
        response = self.post("auth/register", self.data)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["email"], "vali@example.com")
        self.assertFalse(response.json()["user"]["is_email_verified"])
        self.assertEqual(self.me(response.json()["access"]).status_code, 200)
        self.assertEqual(mail.outbox[0].to, ["vali@example.com"])
        self.assertEqual(mail.outbox[0].subject, "Подтвердите email")
        self.assertIn("/ru/verify-email#", mail.outbox[0].body)

    def test_wrong_data_is_refused_with_codes(self):
        cases = [
            ("email", "ALI@example.com", "unique"),
            ("email", "not-an-email", "invalid"),
            ("username", "ALI", "unique"),
            ("username", "a b", "invalid"),
            ("username", "ab", "min_length"),
            ("password", "abc", "password_too_short"),
            ("password", "8375620194", "password_entirely_numeric"),
            ("password", "vali_1vali_1"[:7] + "x", "password_too_similar"),
            ("password", "", "blank"),
            ("site_language", "de", "invalid_choice"),
        ]
        for field, value, code in cases:
            with self.subTest(field=field, value=value):
                cache.clear()
                self.assertError(self.post("auth/register", {**self.data, field: value}), 400, field, code)
        self.assertEqual(User.objects.count(), 1)

    def test_cannot_make_yourself_admin(self):
        self.post("auth/register", {**self.data, "is_staff": True, "is_superuser": True, "is_email_verified": True})
        user = User.objects.get(username="vali_1")
        self.assertFalse(user.is_staff or user.is_superuser or user.is_email_verified)

    def test_email_problem_does_not_break_registration(self):
        no_redis = patch("apps.accounts.tasks.send_email.delay", side_effect=send_email.OperationalError)
        with no_redis, self.assertLogs("apps.core.queue"):
            self.assertEqual(self.post("auth/register", self.data).status_code, 201)

    def test_other_websites_cannot_send_a_form(self):
        self.assertEqual(self.client.post("/api/v1/auth/register", self.data).status_code, 415)


class LoginTests(ApiTestCase):
    def test_login_and_cookie(self):
        response = self.login(email="ALI@example.com")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("refresh", response.json())
        cookie = self.client.cookies["refresh_token"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(cookie["path"], "/api/v1/auth")
        self.assertEqual(cookie["max-age"], 30 * 24 * 60 * 60)

    @override_settings(DEBUG=False)
    def test_cookie_needs_https_in_production(self):
        self.login()
        self.assertTrue(self.client.cookies["refresh_token"]["secure"])

    def test_all_failures_look_the_same(self):
        User.objects.create_user("out@example.com", "out", PASSWORD, is_active=False)
        answers = [
            self.login(password=NEW_PASSWORD),
            self.login(email="nobody@example.com"),
            self.login(email="out@example.com"),
        ]
        self.assertEqual({answer.status_code for answer in answers}, {400})
        self.assertEqual(len({answer.content for answer in answers}), 1)
        self.assertError(answers[0], 400, "non_field_errors", "wrong_login")

    def test_guessing_one_account_is_limited(self):
        for _ in range(5):
            self.assertEqual(self.login(password=NEW_PASSWORD).status_code, 400)
        self.assertEqual(self.login().status_code, 429)
        self.assertEqual(self.login(email="other@example.com").status_code, 400)

    def test_fake_address_header_does_not_avoid_the_limit(self):
        codes = [
            self.client.post(
                "/api/v1/auth/login",
                {"email": f"u{number}@example.com", "password": "x"},
                content_type="application/json",
                headers={"X-Forwarded-For": f"10.0.0.{number}"},
            ).status_code
            for number in range(31)
        ]
        self.assertEqual(codes[-1], 429)


class AccessTokenTests(ApiTestCase):
    def test_suspended_user_is_refused_at_once(self):
        access = self.login().json()["access"]
        User.objects.update(is_active=False)
        self.assertEqual(self.me(access).status_code, 401)
        self.assertEqual(self.post("auth/refresh").status_code, 401)

    def test_bad_tokens_are_refused(self):
        access = self.login().json()["access"]
        good = jwt.decode(access, settings.JWT_SECRET_KEY, algorithms=["HS256"])
        other_key = secrets.token_hex(32)

        def signed(key=settings.JWT_SECRET_KEY, algorithm="HS256", **changes):
            return jwt.encode({**good, **changes}, key, algorithm=algorithm)

        bad = {
            "expired": signed(exp=timezone.now() - timedelta(seconds=1)),
            "other key": signed(key=other_key),
            "no signature": signed(key=None, algorithm="none"),
            "other algorithm": signed(algorithm="HS512"),
            "refresh token used as access token": self.cookie(),
            "deleted user": signed(sub="999999"),
            "no expiry": jwt.encode(
                {key: value for key, value in good.items() if key != "exp"}, settings.JWT_SECRET_KEY, algorithm="HS256"
            ),
            "nonsense": "abc",
        }
        self.assertEqual(self.me(signed()).status_code, 200)
        for name, token in bad.items():
            with self.subTest(name):
                self.assertEqual(self.me(token).status_code, 401)

    def test_guest_gets_401(self):
        self.assertEqual(self.client.get("/api/v1/me").status_code, 401)


class RefreshTests(ApiTestCase):
    def refresh_with(self, token):
        self.client.cookies["refresh_token"] = token
        return self.post("auth/refresh")

    def test_guest_is_not_an_error(self):
        self.assertEqual(self.post("auth/refresh").status_code, 204)

    def test_refresh_gives_a_new_pair(self):
        self.login()
        old = self.cookie()
        response = self.post("auth/refresh")
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(self.cookie(), old)
        self.assertEqual(self.me(response.json()["access"]).json()["username"], "ali")

    def test_two_tabs_at_the_same_time_are_fine(self):
        self.login()
        old = self.cookie()
        self.assertEqual(self.refresh_with(old).status_code, 200)
        self.assertEqual(self.refresh_with(old).status_code, 200)

    def test_stolen_token_ends_the_whole_login_but_not_other_devices(self):
        phone = self.client_class()
        self.login(client=phone)
        self.login()
        old = self.cookie()
        self.refresh_with(old)
        newest = self.cookie()
        RefreshToken.objects.filter(used_at__isnull=False).update(used_at=timezone.now() - timedelta(minutes=1))

        self.assertEqual(self.refresh_with(old).status_code, 401)
        self.assertEqual(self.refresh_with(newest).status_code, 401)
        self.assertEqual(self.post("auth/refresh", client=phone).status_code, 200)

    def test_access_token_cannot_refresh(self):
        self.assertEqual(self.refresh_with(self.login().json()["access"]).status_code, 401)

    def test_logout_ends_this_login(self):
        self.login()
        token = self.cookie()
        self.assertEqual(self.post("auth/logout").status_code, 204)
        self.assertEqual(self.cookie(), "")
        self.assertEqual(self.refresh_with(token).status_code, 401)

    def test_cleanup_deletes_only_expired_tokens(self):
        self.login()
        self.login()
        first = RefreshToken.objects.first()
        RefreshToken.objects.filter(pk=first.pk).update(expires_at=timezone.now() - timedelta(days=1))
        call_command("clean_tokens", verbosity=0, stdout=open("/dev/null", "w"))
        self.assertEqual(RefreshToken.objects.count(), 1)


class VerifyEmailTests(ApiTestCase):
    def test_link_verifies_the_email(self):
        self.post("auth/verify-email/resend", access=self.login().json()["access"])
        token = self.token_from_email()
        self.assertEqual(self.post("auth/verify-email", {"token": token}).status_code, 204)
        self.assertEqual(self.post("auth/verify-email", {"token": token}).status_code, 204)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_email_verified)

    def test_changed_or_old_link_is_refused(self):
        self.post("auth/verify-email/resend", access=self.login().json()["access"])
        token = self.token_from_email()
        self.assertEqual(self.post("auth/verify-email", {"token": token[:-1] + "!"}).json()["code"], "link_not_valid")
        with override_settings(VERIFY_EMAIL_LIFETIME=timedelta(seconds=-1)):
            self.assertError(self.post("auth/verify-email", {"token": token}), 400)

    def test_verified_user_gets_no_more_emails(self):
        User.objects.update(is_email_verified=True)
        self.post("auth/verify-email/resend", access=self.login().json()["access"])
        self.assertEqual(mail.outbox, [])


class ForgotPasswordTests(ApiTestCase):
    def test_person_gets_back_in_and_old_logins_end(self):
        old_access = self.login().json()["access"]
        old_refresh = self.cookie()
        self.post("auth/password/forgot", {"email": "ALI@example.com"})
        token = self.token_from_email()
        self.assertIn("/uz/reset-password#", mail.outbox[0].body)

        self.assertEqual(self.post("auth/password/reset", {"token": token, "password": NEW_PASSWORD}).status_code, 204)
        self.assertEqual(self.me(old_access).status_code, 401)
        self.client.cookies["refresh_token"] = old_refresh
        self.assertEqual(self.post("auth/refresh").status_code, 401)
        self.assertEqual(self.login().status_code, 400)
        self.assertTrue(self.login(NEW_PASSWORD).json()["user"]["is_email_verified"])

        again = self.post("auth/password/reset", {"token": token, "password": PASSWORD})
        self.assertEqual(again.json()["code"], "link_not_valid")

    def test_answer_does_not_show_which_emails_exist(self):
        known = self.post("auth/password/forgot", {"email": "ali@example.com"})
        unknown = self.post("auth/password/forgot", {"email": "nobody@example.com"})
        self.assertEqual((known.status_code, known.content), (unknown.status_code, unknown.content))
        self.assertEqual(len(mail.outbox), 1)

    def test_weak_password_keeps_the_link_working(self):
        self.post("auth/password/forgot", {"email": "ali@example.com"})
        token = self.token_from_email()
        weak = self.post("auth/password/reset", {"token": token, "password": "123"})
        self.assertError(weak, 400, "password", "password_too_short")
        self.assertEqual(self.post("auth/password/reset", {"token": token, "password": NEW_PASSWORD}).status_code, 204)

    def test_broken_links_are_refused(self):
        for token in ["abc", "a.b", "a.b.c", "MQ.xxx-yyy", "////.x", "é.x"]:
            with self.subTest(token):
                response = self.post("auth/password/reset", {"token": token, "password": NEW_PASSWORD})
                self.assertEqual(response.json()["code"], "link_not_valid")

    def test_one_inbox_cannot_be_flooded(self):
        codes = [self.post("auth/password/forgot", {"email": "ali@example.com"}).status_code for _ in range(4)]
        self.assertEqual(codes, [204, 204, 204, 429])


class ChangePasswordTests(ApiTestCase):
    def test_this_device_stays_and_others_end(self):
        phone = self.client_class()
        self.login(client=phone)
        old_access = self.login().json()["access"]
        data = {"current_password": PASSWORD, "password": NEW_PASSWORD}
        response = self.post("auth/password/change", data, access=old_access)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.me(response.json()["access"]).status_code, 200)
        self.assertEqual(self.me(old_access).status_code, 401)
        self.assertEqual(self.post("auth/refresh").status_code, 200)
        self.assertEqual(self.post("auth/refresh", client=phone).status_code, 401)

    def test_needs_the_current_password(self):
        access = self.login().json()["access"]
        data = {"current_password": NEW_PASSWORD, "password": NEW_PASSWORD}
        self.assertError(
            self.post("auth/password/change", data, access=access), 400, "current_password", "wrong_password"
        )
        self.assertEqual(self.post("auth/password/change", data).status_code, 401)


class ChangeEmailTests(ApiTestCase):
    def ask(self, email="new@example.com", password=PASSWORD):
        access = self.login().json()["access"]
        return self.post("auth/email/change", {"current_password": password, "email": email}, access=access)

    def test_new_address_must_be_confirmed(self):
        self.assertEqual(self.ask().status_code, 204)
        self.assertEqual(mail.outbox[0].to, ["new@example.com"])
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "ali@example.com")

        token = self.token_from_email()
        self.assertEqual(self.post("auth/email/confirm", {"token": token}).status_code, 204)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@example.com")
        self.assertTrue(self.user.is_email_verified)
        self.assertEqual(mail.outbox[1].to, ["ali@example.com"])
        self.assertError(self.post("auth/email/confirm", {"token": token}), 400)

    def test_wrong_password_or_taken_email_is_refused(self):
        User.objects.create_user("vali@example.com", "vali", PASSWORD)
        self.assertError(self.ask(password=NEW_PASSWORD), 400, "current_password", "wrong_password")
        self.assertError(self.ask(email="VALI@example.com"), 400, "email", "unique")

    def test_address_taken_after_the_email_was_sent(self):
        self.ask()
        User.objects.create_user("new@example.com", "fast", PASSWORD)
        self.assertError(self.post("auth/email/confirm", {"token": self.token_from_email()}), 400)

    def test_new_password_cancels_a_waiting_change(self):
        self.ask()
        self.user.refresh_from_db()
        self.user.set_password(NEW_PASSWORD)
        self.user.save()
        self.assertError(self.post("auth/email/confirm", {"token": self.token_from_email()}), 400)

    def test_verify_link_cannot_be_used_as_another_link(self):
        self.post("auth/verify-email/resend", access=self.login().json()["access"])
        self.assertError(self.post("auth/email/confirm", {"token": self.token_from_email()}), 400)


class MeTests(ApiTestCase):
    def test_only_the_language_can_be_changed_here(self):
        access = self.login().json()["access"]
        response = self.client.patch(
            "/api/v1/me",
            {"site_language": "en", "email": "x@example.com", "is_email_verified": True},
            content_type="application/json",
            headers={"Authorization": f"Bearer {access}"},
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.site_language, "en")
        self.assertEqual(self.user.email, "ali@example.com")
        self.assertFalse(self.user.is_email_verified)
