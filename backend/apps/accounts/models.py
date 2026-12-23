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
