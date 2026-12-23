from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle


class EmailThrottle(SimpleRateThrottle):
    """Counts tries for one email address, even when they come from many computers.

    It counts unknown addresses too, so it does not show which accounts exist.
    """

    def get_cache_key(self, request, view):
        email = request.data.get("email") if isinstance(request.data, dict) else None
        if not isinstance(email, str):
            return None
        return self.cache_format % {"scope": self.scope, "ident": email.strip().lower()[:254].encode().hex()}


class LoginEmailThrottle(EmailThrottle):
    scope = "login-email"


class ForgotEmailThrottle(EmailThrottle):
    scope = "forgot-email"


class UploadThrottle(UserRateThrottle):
    """Counts pictures and proof files together. Opening them is not counted."""

    scope = "upload"

    def allow_request(self, request, view):
        return request.method != "PUT" or super().allow_request(request, view)


class CreateThrottle(UserRateThrottle):
    """Counts new profiles, novels and editions together. Reading is not counted."""

    scope = "create"

    def allow_request(self, request, view):
        return request.method != "POST" or super().allow_request(request, view)
