from django.conf import settings
from django.db import models
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from apps.accounts.models import Profile
from apps.core.slugs import free_slug


class Language(models.Model):
    code = models.SlugField(max_length=10, unique=True)
    name = models.CharField(max_length=50, help_text="In the language itself, for example Oʻzbekcha.")
    is_active = models.BooleanField(
        default=False,
        help_text="On: novels can be published in it. Off: it can only be the original language of a novel.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class Genre(models.Model):
    slug = models.SlugField(unique=True)
    name_uz = models.CharField(max_length=50)
    name_en = models.CharField(max_length=50)
    name_ru = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name_en"]

    def __str__(self):
        return self.name_en


class NovelQuerySet(models.QuerySet):
    def published(self):
        return self.filter(Exists(Edition.objects.published().filter(novel=OuterRef("pk"))))

    def visible_to(self, user):
        """A novel without a published edition is a secret between its creator and the admins."""
        if user.is_staff:
            return self
        if not user.is_authenticated:
            return self.published()
        return self.published() | self.filter(created_by=user)


class Novel(models.Model):
    """The story itself, in any language."""

    class Status(models.TextChoices):
        ONGOING = "ongoing", "Ongoing"
        COMPLETED = "completed", "Completed"
        ON_HOLD = "on_hold", "On hold"

    slug = models.SlugField(max_length=80, unique=True, blank=True, help_text="Empty: made from the title.")
    original_title = models.CharField(max_length=200)
    original_language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="+")
    original_url = models.URLField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ONGOING)
    genres = models.ManyToManyField(Genre, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = NovelQuerySet.as_manager()

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = free_slug(Novel, self.original_title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.original_title


class EditionQuerySet(models.QuerySet):
    def published(self):
        return self.filter(state=Edition.State.PUBLISHED)

    def locked(self):
        """Sent to an admin, or published at least once. Only an admin may change the credits and the rights."""
        return self.filter(Q(state=Edition.State.PENDING) | Q(published_at__isnull=False))


class Edition(models.Model):
    """One language version of a novel."""

    class State(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending", "Pending"
        PUBLISHED = "published", "Published"
        REJECTED = "rejected", "Rejected"
        HIDDEN = "hidden", "Hidden"

    class RightsBasis(models.TextChoices):
        OWN_WORK = "own_work", "My own work"
        PERMISSION = "permission", "I have the author's permission"
        PUBLIC_DOMAIN = "public_domain", "Public domain"
        NOT_CONFIRMED = "not_confirmed", "Not confirmed yet"

    novel = models.ForeignKey(Novel, on_delete=models.CASCADE, related_name="editions")
    language = models.ForeignKey(Language, on_delete=models.PROTECT, limit_choices_to={"is_active": True})
    title = models.CharField(max_length=200)
    synopsis = models.TextField(max_length=5000, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="editions")
    state = models.CharField(max_length=10, choices=State.choices, default=State.DRAFT)
    rights_basis = models.CharField(
        max_length=20, choices=RightsBasis.choices, default=RightsBasis.NOT_CONFIRMED
    )
    published_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = EditionQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["novel", "language"],
                condition=Q(state="published"),
                name="edition_one_published_per_language",
                violation_error_message="This novel already has a published edition in this language.",
            ),
            models.CheckConstraint(
                condition=~Q(state="published", rights_basis="not_confirmed"),
                name="edition_published_needs_rights",
                violation_error_message="Choose a rights basis first. Not confirmed editions stay private.",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.state == self.State.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.language})"


class Credit(models.Model):
    """A name on a novel. It points to a Profile, never to a User, so every name is a link."""

    profile = models.ForeignKey(Profile, on_delete=models.PROTECT, related_name="%(class)ss")
    position = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        ordering = ["position", "id"]

    def __str__(self):
        return str(self.profile)


class NovelAuthor(Credit):
    novel = models.ForeignKey(Novel, on_delete=models.CASCADE, related_name="authors")

    class Meta(Credit.Meta):
        constraints = [models.UniqueConstraint(fields=["novel", "profile"], name="novel_author_once")]


class EditionTranslator(Credit):
    edition = models.ForeignKey(Edition, on_delete=models.CASCADE, related_name="translators")

    class Meta(Credit.Meta):
        constraints = [models.UniqueConstraint(fields=["edition", "profile"], name="edition_translator_once")]
