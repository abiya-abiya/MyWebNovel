import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.db.models.functions import Lower
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.core.images import delete_file_later
from apps.core.slugs import free_slug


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
    """A person who can log in. Their public page is a separate Profile."""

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

    def save(self, *args, **kwargs):
        # Here and not in the manager, because the admin panel does not use the manager.
        is_new = self._state.adding
        with transaction.atomic():
            super().save(*args, **kwargs)
            if is_new:
                Profile.objects.create(user=self, display_name=self.username, created_by=self)

    def __str__(self):
        return self.username


class Profile(models.Model):
    """The public page of a person. Without a user, it is a person who has no account here."""

    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)
    slug = models.SlugField(max_length=80, unique=True, blank=True, help_text="Empty: made from the name.")
    display_name = models.CharField(max_length=150)
    bio = models.TextField(max_length=1000, blank=True)
    avatar = models.FileField(upload_to="avatars", blank=True, editable=False)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_profiles"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = free_slug(Profile, self.display_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.display_name} ({self.slug})"


@receiver(post_delete, sender=Profile)
def delete_avatar(instance, **kwargs):
    delete_file_later(instance.avatar)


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
