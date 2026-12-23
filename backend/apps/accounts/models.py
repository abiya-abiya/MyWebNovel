import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create(self, email, username, password, **extra):
        if not email:
            raise ValueError("Email is required.")
        if not username:
            raise ValueError("Username is required.")
        user = self.model(email=email.strip().lower(), username=username.strip(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, username, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, username, password, **extra)

    def create_superuser(self, email, username, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, is_email_verified=True)
        return self._create(email, username, password, **extra)

    def get_by_natural_key(self, email):
        # Ali@Example.com and ali@example.com are the same account.
        return self.get(email__iexact=email)


class User(AbstractUser):
    """A person who can log in. Their public page is a separate Profile (milestone 2)."""

    class SiteLanguage(models.TextChoices):
        UZBEK = "uz", "Oʻzbekcha"
        ENGLISH = "en", "English"
        RUSSIAN = "ru", "Русский"

    # The public name lives in Profile, so Django's two name fields are not needed.
    first_name = None
    last_name = None

    email = models.EmailField(unique=True)
    is_email_verified = models.BooleanField(default=False)
    site_language = models.CharField(
        max_length=2, choices=SiteLanguage.choices, default=SiteLanguage.UZBEK
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(Lower("email"), name="user_email_any_case_unique"),
            models.UniqueConstraint(Lower("username"), name="user_username_any_case_unique"),
        ]

    def clean(self):
        super().clean()
        self.email = self.email.lower()

    def __str__(self):
        return self.username


class RefreshToken(models.Model):
    """One long login token. The token itself is never stored, only its ID."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="refresh_tokens")
    jti = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    # Every refresh makes a new token in the same family. One family is one login.
    family = models.UUIDField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user} {self.created_at:%Y-%m-%d %H:%M}"
