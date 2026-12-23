from django.conf import settings
from django.db import models, transaction
from django.db.models import F, Q
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from apps.accounts.models import Profile
from apps.novels.models import Chapter, Edition, Novel, Paragraph

IS_VISIBLE = Q(is_deleted=False, is_hidden=False)


class CommentQuerySet(models.QuerySet):
    def visible(self):
        return self.filter(IS_VISIBLE)

    def readable(self):
        """Visible comments under text that readers can open now."""
        return self.visible().filter(paragraph__in=Paragraph.objects.readable())


class Comment(models.Model):
    paragraph = models.ForeignKey(Paragraph, on_delete=models.CASCADE, related_name="comments")
    # Empty after the writer deleted their account.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    # Replies are one level deep: a parent never has a parent.
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="replies")
    body = models.TextField(max_length=2000)
    edited_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False)
    is_hidden = models.BooleanField(default=False)
    like_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = CommentQuerySet.as_manager()

    class Meta:
        indexes = [models.Index(fields=["paragraph", "parent", "-created_at"])]

    def __str__(self):
        return self.body[:50]

    def set_visibility(self, **flags):
        """The only way to delete, hide or show a comment, so comment_count stays correct."""
        with transaction.atomic():
            comment = Comment.objects.select_for_update(no_key=True).get(pk=self.pk)
            before = not (comment.is_deleted or comment.is_hidden)
            for name, value in flags.items():
                setattr(comment, name, value)
            comment.save(update_fields=list(flags))
            change = int(not (comment.is_deleted or comment.is_hidden)) - before
            if change:
                count_comment(comment.paragraph_id, change)


def count_comment(paragraph_id, change):
    Paragraph.objects.filter(pk=paragraph_id).update(comment_count=F("comment_count") + change)


class Like(models.Model):
    """like_count of the target changes in the signals below, also when an account is deleted."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class CommentLike(Like):
    target = models.ForeignKey(Comment, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "target"], name="comment_like_once")]


class NovelLike(Like):
    target = models.ForeignKey(Novel, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "target"], name="novel_like_once")]


@receiver(post_save, sender=CommentLike)
@receiver(post_save, sender=NovelLike)
def add_like(instance, created, **kwargs):
    if created:
        change_likes(instance, 1)


@receiver(post_delete, sender=CommentLike)
@receiver(post_delete, sender=NovelLike)
def remove_like(instance, **kwargs):
    change_likes(instance, -1)


def change_likes(like, change):
    target = like._meta.get_field("target").related_model
    target.objects.filter(pk=like.target_id).update(like_count=F("like_count") + change)


class LibraryItem(models.Model):
    """A saved novel. Saving also means following: a new chapter of the edition gives a notification."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    novel = models.ForeignKey(Novel, on_delete=models.CASCADE)
    edition = models.ForeignKey(Edition, on_delete=models.CASCADE)
    last_chapter_number = models.PositiveIntegerField(null=True, blank=True)
    notify = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "novel"], name="library_novel_once")]


class NotificationQuerySet(models.QuerySet):
    def shown(self):
        """Without notices about text or comments that were hidden later."""
        Type = Notification.Type
        return self.filter(
            Q(type__in=[Type.EDITION_APPROVED, Type.EDITION_REJECTED])
            | Q(type=Type.NEW_CHAPTER, chapter__in=Chapter.objects.readable())
            | Q(type=Type.COMMENT_REPLY, comment__in=Comment.objects.readable())
        )


class Notification(models.Model):
    class Type(models.TextChoices):
        NEW_CHAPTER = "new_chapter", "New chapter"
        COMMENT_REPLY = "comment_reply", "Reply to a comment"
        EDITION_APPROVED = "edition_approved", "Edition approved"
        EDITION_REJECTED = "edition_rejected", "Edition rejected"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    type = models.CharField(max_length=20, choices=Type.choices)
    edition = models.ForeignKey(Edition, on_delete=models.CASCADE)
    chapter = models.ForeignKey(Chapter, on_delete=models.CASCADE, null=True, blank=True)
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = NotificationQuerySet.as_manager()

    class Meta:
        indexes = [models.Index(fields=["user", "-created_at"])]
        constraints = [
            # The job may run twice. The second time must add nothing.
            models.UniqueConstraint(
                fields=["user", "chapter"], condition=Q(type="new_chapter"), name="new_chapter_notice_once"
            )
        ]


class Report(models.Model):
    class Reason(models.TextChoices):
        COPYRIGHT = "copyright", "Copyright"
        ILLEGAL = "illegal", "Illegal"
        SEXUAL = "sexual", "Sexually explicit"
        HARASSMENT = "harassment", "Hate or harassment"
        SPAM = "spam", "Spam"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"

    TARGETS = ["edition", "chapter", "comment", "profile"]

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports"
    )
    reporter_email = models.EmailField(blank=True)
    edition = models.ForeignKey(Edition, on_delete=models.CASCADE, null=True, blank=True)
    chapter = models.ForeignKey(Chapter, on_delete=models.CASCADE, null=True, blank=True)
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, null=True, blank=True)
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, null=True, blank=True)
    reason = models.CharField(max_length=20, choices=Reason.choices)
    details = models.TextField(max_length=2000, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="handled_reports"
    )
    handled_at = models.DateTimeField(null=True, blank=True)
    admin_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(edition__isnull=False, chapter=None, comment=None, profile=None)
                    | Q(edition=None, chapter__isnull=False, comment=None, profile=None)
                    | Q(edition=None, chapter=None, comment__isnull=False, profile=None)
                    | Q(edition=None, chapter=None, comment=None, profile__isnull=False)
                ),
                name="report_one_target",
            )
        ]

    @property
    def target(self):
        return next(getattr(self, name) for name in self.TARGETS if getattr(self, f"{name}_id"))

    def close(self, status, admin):
        self.status, self.handled_by, self.handled_at = status, admin, timezone.now()
        self.save(update_fields=["status", "handled_by", "handled_at"])

    def __str__(self):
        return f"{self.get_reason_display()}: {self.target}"
