from rest_framework.permissions import IsAuthenticated


class IsVerified(IsAuthenticated):
    """A logged-in user who confirmed their email. Guests get 401, unverified users get 403."""

    code = "email_not_verified"

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.is_email_verified
