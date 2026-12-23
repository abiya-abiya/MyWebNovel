"""Signed links that we send by email. They need no database table."""

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .models import User

VERIFY = "accounts.verify-email"
CHANGE = "accounts.change-email"


class InvalidLink(Exception):
    pass


def _open(token, salt, lifetime):
    try:
        data = signing.loads(token, salt=salt, max_age=lifetime)
    except signing.BadSignature as error:
        raise InvalidLink from error
    user = User.objects.filter(pk=data["user"], is_active=True).first()
    if user is None:
        raise InvalidLink
    return user, data


def make_verify_token(user):
    return signing.dumps({"user": user.pk, "email": user.email}, salt=VERIFY)


def open_verify_token(token):
    user, data = _open(token, VERIFY, settings.VERIFY_EMAIL_LIFETIME)
    if user.email != data["email"]:
        raise InvalidLink
    return user


def _password_mark(user):
    return salted_hmac(CHANGE, user.password, algorithm="sha256").hexdigest()


def make_change_token(user, new_email):
    data = {"user": user.pk, "old": user.email, "new": new_email, "mark": _password_mark(user)}
    return signing.dumps(data, salt=CHANGE)


def open_change_token(token):
    """Works once, and stops working if the password was changed after it was sent."""
    user, data = _open(token, CHANGE, settings.CHANGE_EMAIL_LIFETIME)
    if user.email != data["old"] or not constant_time_compare(data["mark"], _password_mark(user)):
        raise InvalidLink
    return user, data["new"]


def make_reset_token(user):
    # Django's own generator: works once and stops working after the next login.
    return f"{urlsafe_base64_encode(str(user.pk).encode())}.{default_token_generator.make_token(user)}"


def open_reset_token(token):
    try:
        user_part, secret_part = token.split(".")
        user = User.objects.filter(pk=int(force_str(urlsafe_base64_decode(user_part))), is_active=True).first()
    except (ValueError, OverflowError) as error:
        raise InvalidLink from error
    if user is None or not default_token_generator.check_token(user, secret_part):
        raise InvalidLink
    return user
