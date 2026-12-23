from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import Profile
from apps.accounts.serializers import PersonSerializer
from apps.core.images import ImageAddressField
from apps.novels.models import Chapter, Edition
from apps.novels.serializers import LanguageNameSerializer

from .models import Comment, LibraryItem, Notification, Report


class CommentSerializer(serializers.ModelSerializer):
    """A comment for the panel. Never send the text of a deleted or hidden comment."""

    author = serializers.SerializerMethodField()
    body = serializers.SerializerMethodField()
    is_gone = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    is_liked = serializers.BooleanField()
    reply_count = serializers.IntegerField()

    class Meta:
        model = Comment
        fields = [
            "id", "parent", "author", "body", "is_gone", "is_mine", "is_liked", "like_count", "reply_count",
            "created_at", "edited_at",
        ]  # fmt: skip

    def get_is_gone(self, comment) -> bool:
        return comment.is_deleted or comment.is_hidden

    @extend_schema_field(PersonSerializer(allow_null=True))
    def get_author(self, comment):
        """null: a deleted user, or a comment that is gone."""
        profile = getattr(comment.user, "profile", None)
        return PersonSerializer(profile).data if profile and not self.get_is_gone(comment) else None

    def get_body(self, comment) -> str:
        return "" if self.get_is_gone(comment) else comment.body

    def get_is_mine(self, comment) -> bool:
        return comment.user_id is not None and comment.user_id == self.context["request"].user.pk


class CommentEditSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=2000)


class CommentWriteSerializer(CommentEditSerializer):
    parent = serializers.IntegerField(allow_null=True, default=None, max_value=2**63 - 1)


class LikeSerializer(serializers.Serializer):
    is_liked = serializers.BooleanField()
    like_count = serializers.IntegerField()


class LibraryItemSerializer(serializers.ModelSerializer):
    slug = serializers.CharField(source="novel.slug")
    cover = ImageAddressField(source="novel.cover")
    title = serializers.CharField(source="edition.title")
    language = LanguageNameSerializer(source="edition.language")
    last_published = serializers.IntegerField(allow_null=True)

    class Meta:
        model = LibraryItem
        fields = ["slug", "cover", "title", "language", "last_chapter_number", "last_published", "notify"]


class LibraryStateSerializer(serializers.ModelSerializer):
    language = serializers.CharField(source="edition.language.code")

    class Meta:
        model = LibraryItem
        fields = ["language", "last_chapter_number", "notify"]


class MineSerializer(serializers.Serializer):
    """What this user did with a novel."""

    is_liked = serializers.BooleanField()
    library = LibraryStateSerializer(allow_null=True)


class LibraryWriteSerializer(serializers.Serializer):
    language = serializers.SlugField()
    last_chapter_number = serializers.IntegerField(min_value=0, max_value=100_000, required=False)
    notify = serializers.BooleanField(required=False)


class NotificationSerializer(serializers.ModelSerializer):
    novel = serializers.CharField(source="edition.novel.slug")
    language = serializers.CharField(source="edition.language.code")
    title = serializers.CharField(source="edition.title")
    number = serializers.IntegerField(source="chapter.number", allow_null=True, default=None)
    paragraph = serializers.UUIDField(source="comment.paragraph_id", allow_null=True, default=None)
    author = serializers.SerializerMethodField()
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            "id", "type", "novel", "edition", "language", "title", "number", "paragraph", "author", "is_read",
            "created_at",
        ]  # fmt: skip

    def get_is_read(self, notice) -> bool:
        return notice.read_at is not None

    def get_author(self, notice) -> str:
        """Who wrote the reply."""
        profile = getattr(notice.comment and notice.comment.user, "profile", None)
        return profile.display_name if profile else ""


class UnreadSerializer(serializers.Serializer):
    count = serializers.IntegerField()


class ReadSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.IntegerField(max_value=2**63 - 1), required=False, max_length=100, help_text="Empty: all."
    )


class ReportSerializer(serializers.ModelSerializer):
    """Only things that the visitor can see now can be reported, so a draft stays a secret."""

    edition = serializers.PrimaryKeyRelatedField(queryset=Edition.objects.published(), required=False)
    chapter = serializers.PrimaryKeyRelatedField(queryset=Chapter.objects.readable(), required=False)
    comment = serializers.PrimaryKeyRelatedField(queryset=Comment.objects.readable(), required=False)
    profile = serializers.SlugRelatedField(slug_field="slug", queryset=Profile.objects.all(), required=False)

    class Meta:
        model = Report
        fields = [*Report.TARGETS, "reason", "details", "reporter_email"]

    def validate(self, data):
        if sum(name in data for name in Report.TARGETS) != 1:
            raise serializers.ValidationError("Report exactly one thing.", code="one_target")
        if self.context["request"].user.is_authenticated:
            data["reporter_email"] = ""  # We know the account.
        elif not data.get("reporter_email"):
            raise serializers.ValidationError({"reporter_email": "Guests must give an email."}, code="required")
        return data
