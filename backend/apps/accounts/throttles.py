from rest_framework.throttling import SimpleRateThrottle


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
