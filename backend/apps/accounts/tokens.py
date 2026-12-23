"""Creates and checks login tokens.

Access token: short life, sent with each request, never stored in the database.
Refresh token: long life, works once, and has a row in RefreshToken.
"""

import uuid
from dataclasses import dataclass

import jwt
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import RefreshToken, User

ALGORITHM = "HS256"


class InvalidToken(Exception):
    pass


@dataclass(frozen=True)
class TokenPair:
    access: str
    refresh: str


def _password_mark(user):
    # Changes when the password changes, so every older token stops working at once.
    return user.get_session_auth_hash()[:32]


def _encode(user, token_type, expires_at, **extra):
    payload = {
        "sub": str(user.pk),
        "type": token_type,
        "pwd": _password_mark(user),
        "iat": timezone.now(),
        "exp": expires_at,
        **extra,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=ALGORITHM)


def _decode(token, token_type):
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "type", "pwd", "exp"]},
        )
    except jwt.InvalidTokenError as error:
        raise InvalidToken from error
    if payload["type"] != token_type:
        raise InvalidToken
    return payload


def _check_user(user, payload):
    if user is None or not user.is_active or payload["pwd"] != _password_mark(user):
        raise InvalidToken


def _lock_user(user_id):
    # Login changes of one user happen one after another, never at the same time.
    return User.objects.select_for_update(no_key=True).filter(pk=user_id).first()


def _create_pair(user, family):
    now = timezone.now()
    row = RefreshToken.objects.create(
        user=user, family=family, expires_at=now + settings.REFRESH_TOKEN_LIFETIME
    )
    return TokenPair(
        access=_encode(user, "access", now + settings.ACCESS_TOKEN_LIFETIME),
        refresh=_encode(user, "refresh", row.expires_at, jti=str(row.jti)),
    )


def start_login(user):
    """Tokens for a new login on one device."""
    return _create_pair(user, family=uuid.uuid4())


def user_from_access_token(token):
    payload = _decode(token, "access")
    user = User.objects.filter(pk=payload["sub"]).first()
    _check_user(user, payload)
    return user


def refresh_login(token):
    """Swap a refresh token for a new pair."""
    payload = _decode(token, "refresh")
    now = timezone.now()

    with transaction.atomic():
        user = _lock_user(payload["sub"])
        _check_user(user, payload)
        row = RefreshToken.objects.filter(jti=payload.get("jti"), user=user).first()
        if row is None or row.revoked_at:
            raise InvalidToken
        stolen = row.used_at and now - row.used_at > settings.REFRESH_TOKEN_REUSE_GRACE
        if stolen:
            # An old token came back. Somebody may have copied it, so end this login.
            RefreshToken.objects.filter(family=row.family).update(revoked_at=now)
        else:
            if not row.used_at:
                row.used_at = now
                row.save(update_fields=["used_at"])
            pair = _create_pair(user, row.family)

    # Raised outside the transaction. Inside it, the update above would be undone.
    if stolen:
        raise InvalidToken
    return user, pair


def end_login(token):
    """Log out on this device. A broken or old token is simply ignored."""
    try:
        payload = _decode(token, "refresh")
    except InvalidToken:
        return
    with transaction.atomic():
        _lock_user(payload["sub"])
        row = RefreshToken.objects.filter(jti=payload.get("jti")).first()
        if row:
            RefreshToken.objects.filter(family=row.family).update(revoked_at=timezone.now())
