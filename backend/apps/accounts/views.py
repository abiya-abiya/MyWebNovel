from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import update_last_login
from django.db import IntegrityError, transaction
from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import APIException, AuthenticationFailed, ValidationError
from rest_framework.generics import ListCreateAPIView, RetrieveAPIView, RetrieveUpdateAPIView, UpdateAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.permissions import IsVerified
from apps.core.slugs import to_slug
from apps.core.views import ImageView

from . import email_links, emails, tokens
from .deletion import delete_account
from .models import Profile, User
from .serializers import (
    ChangeEmailSerializer,
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    ForgotPasswordSerializer,
    LoginAnswerSerializer,
    LoginSerializer,
    MeSerializer,
    ProfileSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    TokenSerializer,
    check_password_strength,
)
from .throttles import CreateThrottle, ForgotEmailThrottle, LoginEmailThrottle

COOKIE_NAME = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


class LinkNotValid(APIException):
    status_code = 400
    default_code = "link_not_valid"
    default_detail = "This link is old or was already used."


def login_answer(user, pair, status=200):
    """The access token goes in the answer, the refresh token in a cookie that scripts cannot read."""
    response = Response(LoginAnswerSerializer({"access": pair.access, "user": user}).data, status=status)
    response.set_cookie(
        COOKIE_NAME,
        pair.refresh,
        max_age=settings.REFRESH_TOKEN_LIFETIME,
        path=COOKIE_PATH,
        httponly=True,
        secure=not settings.DEBUG,
        samesite="Lax",
    )
    response["Cache-Control"] = "no-store"
    return response


def forget_cookie(response):
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, samesite="Lax")
    return response


class AuthView(APIView):
    """Base for the login pages: open to guests, and limited against bots."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    serializer_class = None

    def read(self, request):
        serializer = self.serializer_class(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class AccountView(AuthView):
    """Base for changes that need a logged-in user."""

    permission_classes = [IsAuthenticated]
    authentication_classes = APIView.authentication_classes


class RegisterView(AuthView):
    serializer_class = RegisterSerializer
    throttle_scope = "register"

    @extend_schema(responses={201: LoginAnswerSerializer})
    def post(self, request):
        data = self.read(request)
        try:
            with transaction.atomic():
                user = User.objects.create_user(**data)
                pair = tokens.start_login(user)
        except IntegrityError as error:
            # Two people sent the same email or username at the same moment.
            raise ValidationError({"non_field_errors": ["Already taken."]}, code="unique") from error
        emails.send_verify_email(user)
        return login_answer(user, pair, status=201)


class LoginView(AuthView):
    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle, LoginEmailThrottle]
    throttle_scope = "login"

    @extend_schema(responses=LoginAnswerSerializer)
    def post(self, request):
        data = self.read(request)
        user = authenticate(request, username=data["email"], password=data["password"])
        if user is None:
            # The same answer for a wrong email, a wrong password and a suspended account.
            raise ValidationError({"non_field_errors": ["Wrong email or password."]}, code="wrong_login")
        update_last_login(None, user)
        return login_answer(user, tokens.start_login(user))


class RefreshView(AuthView):
    throttle_scope = "refresh"

    @extend_schema(request=None, responses={200: LoginAnswerSerializer, 204: None})
    def post(self, request):
        token = request.COOKIES.get(COOKIE_NAME)
        if not token:
            return Response(status=204)  # A guest. This is not an error.
        try:
            user, pair = tokens.refresh_login(token)
        except tokens.InvalidToken:
            response = Response({"code": "token_not_valid", "fields": {}}, status=401)
            return forget_cookie(response)
        return login_answer(user, pair)


class LogoutView(AuthView):
    throttle_scope = "refresh"

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        token = request.COOKIES.get(COOKIE_NAME)
        if token:
            tokens.end_login(token)
        return forget_cookie(Response(status=204))


class VerifyEmailView(AuthView):
    serializer_class = TokenSerializer
    throttle_scope = "email-link"

    @extend_schema(responses={204: None})
    def post(self, request):
        try:
            user = email_links.open_verify_token(self.read(request)["token"])
        except email_links.InvalidLink as error:
            raise LinkNotValid from error
        # The email is checked again here, in case it changed a moment ago.
        User.objects.filter(pk=user.pk, email=user.email).update(is_email_verified=True)
        return Response(status=204)


class ResendVerifyEmailView(AccountView):
    throttle_scope = "send-email"

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        if not request.user.is_email_verified:
            emails.send_verify_email(request.user)
        return Response(status=204)


class ForgotPasswordView(AuthView):
    serializer_class = ForgotPasswordSerializer
    throttle_classes = [ScopedRateThrottle, ForgotEmailThrottle]
    throttle_scope = "send-email"

    @extend_schema(responses={204: None})
    def post(self, request):
        user = User.objects.filter(email__iexact=self.read(request)["email"], is_active=True).first()
        if user:
            emails.send_reset_email(user)
        return Response(status=204)  # The same answer whether or not the account exists.


class ResetPasswordView(AuthView):
    serializer_class = ResetPasswordSerializer
    throttle_scope = "email-link"

    @extend_schema(responses={204: None})
    def post(self, request):
        data = self.read(request)
        try:
            user = email_links.open_reset_token(data["token"])
        except email_links.InvalidLink as error:
            raise LinkNotValid from error
        check_password_strength(data["password"], user)
        user.set_password(data["password"])
        user.is_email_verified = True  # The person has just opened a link from this inbox.
        user.save(update_fields=["password", "is_email_verified"])
        return forget_cookie(Response(status=204))


class ChangePasswordView(AccountView):
    serializer_class = ChangePasswordSerializer
    throttle_scope = "check-password"

    @extend_schema(responses=LoginAnswerSerializer)
    def post(self, request):
        user = request.user
        user.set_password(self.read(request)["password"])
        user.save(update_fields=["password"])
        # All older tokens are dead now. This device gets new ones and stays logged in.
        return login_answer(user, tokens.start_login(user))


class ChangeEmailView(AccountView):
    serializer_class = ChangeEmailSerializer
    throttle_scope = "check-password"

    @extend_schema(responses={204: None})
    def post(self, request):
        emails.send_change_email(request.user, self.read(request)["email"])
        return Response(status=204)


class ConfirmEmailView(AuthView):
    serializer_class = TokenSerializer
    throttle_scope = "email-link"

    @extend_schema(responses={204: None})
    def post(self, request):
        try:
            user, new_email = email_links.open_change_token(self.read(request)["token"])
            old_email = user.email
            user.email = new_email
            user.is_email_verified = True
            with transaction.atomic():
                user.save(update_fields=["email", "is_email_verified"])
        except (email_links.InvalidLink, IntegrityError) as error:
            raise LinkNotValid from error
        emails.send_changed_notice(user, old_email)
        return Response(status=204)


class MeView(RetrieveUpdateAPIView):
    """My own account."""

    serializer_class = MeSerializer
    http_method_names = ["get", "patch", "delete", "options"]

    def get_object(self):
        return self.request.user

    def get_throttles(self):
        # Deleting checks a password, so guessing must be slow.
        self.throttle_scope = "check-password" if self.request.method == "DELETE" else None
        return [ScopedRateThrottle()]

    @extend_schema(request=DeleteAccountSerializer, responses={204: None})
    def delete(self, request):
        serializer = DeleteAccountSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        delete_account(request.user, serializer.validated_data["remove_works"])
        return forget_cookie(Response(status=204))


class MyProfileView(UpdateAPIView):
    """My own public page."""

    serializer_class = ProfileSerializer
    http_method_names = ["patch", "options"]

    def get_object(self):
        return self.request.user.profile


class MyAvatarView(ImageView):
    field = "avatar"
    size = (256, 256)

    def get_object(self):
        return self.request.user.profile


class ProfileListView(ListCreateAPIView):
    """Find a person, or add an author who has no account."""

    serializer_class = ProfileSerializer
    throttle_classes = [CreateThrottle]

    def get_permissions(self):
        return [IsVerified()] if self.request.method == "POST" else [AllowAny()]

    def get_queryset(self):
        # PostgreSQL does not accept the zero character.
        search = self.request.query_params.get("search", "").replace("\0", "").strip()
        if not search:
            return Profile.objects.none()  # We do not give out a list of all our users.
        found = Q(display_name__icontains=search)
        if slug := to_slug(search):
            found |= Q(slug__icontains=slug)  # Finds Oʻtkir when somebody writes O'tkir.
        return Profile.objects.filter(found).order_by("display_name", "id")

    @extend_schema(parameters=[OpenApiParameter("search", str)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class ProfileView(RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = ProfileSerializer
    queryset = Profile.objects.all()
    lookup_field = "slug"
