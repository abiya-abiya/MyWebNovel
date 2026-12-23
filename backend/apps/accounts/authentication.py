from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .tokens import InvalidToken, user_from_access_token


class JWTAuthentication(BaseAuthentication):
    """Reads the header `Authorization: Bearer <access token>`."""

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts or parts[0].lower() != b"bearer":
            return None
        try:
            if len(parts) != 2:
                raise InvalidToken
            return user_from_access_token(parts[1].decode("ascii")), None
        except (InvalidToken, UnicodeDecodeError) as error:
            raise AuthenticationFailed(code="token_not_valid") from error

    def authenticate_header(self, request):
        return "Bearer"


class JWTScheme(OpenApiAuthenticationExtension):
    target_class = JWTAuthentication
    name = "JWT"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
