from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail

from apps.core.images import ImageAddressField

from .models import Profile, User


def check_password_strength(password, user, field="password"):
    try:
        validate_password(password, user)
    except DjangoValidationError as error:
        raise serializers.ValidationError(
            {field: [ErrorDetail("", code=item.code) for item in error.error_list]}
        ) from error


class EmailField(serializers.EmailField):
    def to_internal_value(self, data):
        return super().to_internal_value(data).lower()


class PasswordField(serializers.CharField):
    def __init__(self, **kwargs):
        # Spaces are part of a password. The limit stops very long texts that are slow to hash.
        super().__init__(write_only=True, trim_whitespace=False, max_length=128, **kwargs)


def check_email_is_free(email):
    if User.objects.filter(email__iexact=email).exists():
        raise serializers.ValidationError("This email is taken.", code="unique")


class RegisterSerializer(serializers.Serializer):
    email = EmailField(max_length=254, validators=[check_email_is_free])
    username = serializers.RegexField(r"^[A-Za-z0-9_]+$", min_length=3, max_length=30)
    password = PasswordField()
    site_language = serializers.ChoiceField(User.SiteLanguage.choices, default=User.SiteLanguage.UZBEK)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is taken.", code="unique")
        return value

    def validate(self, data):
        check_password_strength(data["password"], User(email=data["email"], username=data["username"]))
        return data


class LoginSerializer(serializers.Serializer):
    email = EmailField()
    password = PasswordField()


class ForgotPasswordSerializer(serializers.Serializer):
    email = EmailField()


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=2000)


class ResetPasswordSerializer(TokenSerializer):
    password = PasswordField()


class CurrentPasswordSerializer(serializers.Serializer):
    current_password = PasswordField()

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Wrong password.", code="wrong_password")
        return value


class ChangePasswordSerializer(CurrentPasswordSerializer):
    password = PasswordField()

    def validate(self, data):
        check_password_strength(data["password"], self.context["request"].user)
        return data


class DeleteAccountSerializer(CurrentPasswordSerializer):
    remove_works = serializers.BooleanField(default=False)


class ChangeEmailSerializer(CurrentPasswordSerializer):
    email = EmailField(max_length=254, validators=[check_email_is_free])


class ProfileLinkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ["slug", "display_name"]


class PersonSerializer(serializers.ModelSerializer):
    """A name with a picture."""

    avatar = ImageAddressField()

    class Meta:
        model = Profile
        fields = ["slug", "display_name", "avatar"]


class MeSerializer(serializers.ModelSerializer):
    profile = PersonSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "username", "is_email_verified", "site_language", "profile"]
        read_only_fields = ["id", "email", "username", "is_email_verified"]


class LoginAnswerSerializer(serializers.Serializer):
    access = serializers.CharField()
    user = MeSerializer()


class ProfileSerializer(serializers.ModelSerializer):
    """A public page. Never add the email or the user ID here."""

    avatar = ImageAddressField()

    class Meta:
        model = Profile
        fields = ["slug", "display_name", "bio", "avatar"]
        read_only_fields = ["slug"]
