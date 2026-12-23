from django.db import transaction
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import Profile
from apps.accounts.serializers import ProfileLinkSerializer
from apps.core.images import ImageAddressField
from apps.core.slugs import free_slug, to_slug

from .chapters import save_paragraphs
from .models import Chapter, Edition, EditionTranslator, Genre, Language, Novel, NovelAuthor, Paragraph


@extend_schema_field(serializers.ListField(child=serializers.SlugField()))
class SlugListField(serializers.ListField):
    """A list of slugs in, a list of rows out, in the same order. One query for the whole list."""

    child = serializers.SlugField()
    default_error_messages = {
        "does_not_exist": "Not found.",
        "unique": "The same one twice.",
        "max_length": "Too many.",
    }

    def __init__(self, model, **kwargs):
        self.model = model
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        if isinstance(data, list) and len(data) > 20:
            self.fail("max_length")
        slugs = super().to_internal_value(data)
        if len(set(slugs)) != len(slugs):
            self.fail("unique")
        found = self.model.objects.in_bulk(slugs, field_name="slug")
        if len(found) != len(slugs):
            self.fail("does_not_exist")
        return [found[slug] for slug in slugs]


class LanguageField(serializers.SlugRelatedField):
    def __init__(self, **filters):
        super().__init__(slug_field="code", queryset=Language.objects.filter(**filters))

    def to_internal_value(self, data):
        # PostgreSQL does not accept the zero character.
        if not isinstance(data, str) or "\0" in data:
            self.fail("invalid")
        return super().to_internal_value(data)


class LanguageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Language
        fields = ["code", "name", "is_active"]


class LanguageNameSerializer(serializers.ModelSerializer):
    class Meta:
        model = Language
        fields = ["code", "name"]


class GenreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Genre
        fields = ["slug", "name_uz", "name_en", "name_ru"]


@extend_schema_field(ProfileLinkSerializer(many=True))
class CreditsField(serializers.Field):
    def __init__(self, **kwargs):
        super().__init__(read_only=True, **kwargs)

    def to_representation(self, credits):
        return ProfileLinkSerializer([credit.profile for credit in credits.all()], many=True).data


class EditionLinkSerializer(serializers.ModelSerializer):
    language = LanguageNameSerializer()

    class Meta:
        model = Edition
        fields = ["language", "title"]


class WorkSerializer(serializers.ModelSerializer):
    """A novel in the list of somebody's works."""

    cover = ImageAddressField()
    editions = EditionLinkSerializer(source="shown_editions", many=True)

    class Meta:
        model = Novel
        fields = ["slug", "original_title", "cover", "editions"]


class CatalogueSerializer(WorkSerializer):
    """A novel in the public list."""

    authors = CreditsField()

    class Meta(WorkSerializer.Meta):
        fields = [*WorkSerializer.Meta.fields, "status", "authors", "like_count"]


class CatalogueFilterSerializer(serializers.Serializer):
    """The filters of the public list, from the address."""

    search = serializers.CharField(max_length=100, allow_blank=True, default="")
    genre = serializers.SlugField(allow_blank=True, default="")
    language = serializers.SlugField(allow_blank=True, default="")
    status = serializers.ChoiceField(Novel.Status.choices, allow_blank=True, default="")
    sort = serializers.ChoiceField(["new", "updated", "likes"], default="new")


class NovelSerializer(serializers.ModelSerializer):
    original_language = LanguageNameSerializer()
    genres = GenreSerializer(many=True)
    cover = ImageAddressField()
    authors = CreditsField()
    editions = EditionLinkSerializer(source="shown_editions", many=True)

    class Meta:
        model = Novel
        fields = [
            "slug", "original_title", "original_language", "original_url", "status", "genres", "cover",
            "like_count", "authors", "editions",
        ]  # fmt: skip


class EditionSerializer(serializers.ModelSerializer):
    """What readers see."""

    language = LanguageNameSerializer()
    translators = CreditsField()

    class Meta:
        model = Edition
        fields = ["id", "language", "title", "synopsis", "translators"]


class MyEditionSerializer(EditionSerializer):
    """What the owner sees."""

    novel = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    has_proof = serializers.BooleanField(source="rights_proof", read_only=True)
    cover = ImageAddressField(source="novel.cover")
    can_change_cover = serializers.SerializerMethodField()

    class Meta(EditionSerializer.Meta):
        fields = [
            "novel", *EditionSerializer.Meta.fields, "state", "rejection_reason", "rights_basis",
            "has_proof", "published_at", "cover", "can_change_cover",
        ]  # fmt: skip

    def get_can_change_cover(self, edition) -> bool:
        """Translators share the novel, so only the person who added it chooses its cover."""
        return edition.novel.created_by_id == edition.owner_id


def set_credits(model, profiles, **work):
    """Replace the authors of a novel or the translators of an edition."""
    model.objects.filter(**work).delete()
    model.objects.bulk_create(
        [model(**work, profile=profile, position=position) for position, profile in enumerate(profiles)]
    )


def check_not_locked(editions, user):
    if not user.is_staff and editions.locked().exists():
        raise serializers.ValidationError("Only an admin can change this now.", code="locked")


class EditionWriteSerializer(serializers.Serializer):
    """The fields that an owner may send. The state is not here on purpose: see review.py."""

    title = serializers.CharField(max_length=200)
    synopsis = serializers.CharField(max_length=5000, allow_blank=True, default="")
    translators = SlugListField(Profile, default=list)


class EditionUpdateSerializer(EditionWriteSerializer):
    rights_basis = serializers.ChoiceField(Edition.RightsBasis.choices)

    def validate_rights_basis(self, value):
        check_not_locked(Edition.objects.filter(pk=self.instance.pk), self.context["request"].user)
        if value == Edition.RightsBasis.NOT_CONFIRMED and self.instance.state == Edition.State.PUBLISHED:
            raise serializers.ValidationError("A published edition needs confirmed rights.", code="not_confirmed")
        return value

    def validate_translators(self, value):
        check_not_locked(Edition.objects.filter(pk=self.instance.pk), self.context["request"].user)
        return value

    @transaction.atomic
    def update(self, edition, data):
        if "translators" in data:
            set_credits(EditionTranslator, data.pop("translators"), edition=edition)
        for name, value in data.items():
            setattr(edition, name, value)
        edition.save(update_fields=list(data))
        return edition


class EditionCreateSerializer(EditionWriteSerializer):
    language = LanguageField(is_active=True)

    @transaction.atomic
    def create(self, data):
        translators = data.pop("translators")
        edition = Edition.objects.create(**data)
        set_credits(EditionTranslator, translators, edition=edition)
        return edition


class NovelCreateSerializer(EditionCreateSerializer):
    """A novel together with its first edition. The fields are flat, so each error has a clear name."""

    original_title = serializers.CharField(max_length=200)
    original_language = LanguageField()
    original_url = serializers.URLField(max_length=500, allow_blank=True, default="")
    status = serializers.ChoiceField(Novel.Status.choices, default=Novel.Status.ONGOING)
    genres = SlugListField(Genre, default=list)
    authors = SlugListField(Profile, allow_empty=False)

    @transaction.atomic
    def create(self, data):
        genres, authors = data.pop("genres"), data.pop("authors")
        novel = Novel.objects.create(
            # A Chinese title gives no slug, so the title of the first edition is the second choice.
            slug=free_slug(Novel, to_slug(data["original_title"]) or data["title"]),
            created_by=data["owner"],
            **{name: data.pop(name) for name in ["original_title", "original_language", "original_url", "status"]},
        )
        novel.genres.set(genres)
        set_credits(NovelAuthor, authors, novel=novel)
        return super().create({**data, "novel": novel})


class NovelUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(Novel.Status.choices)
    genres = SlugListField(Genre)
    authors = SlugListField(Profile, allow_empty=False)

    def validate_authors(self, value):
        check_not_locked(self.instance.editions, self.context["request"].user)
        return value

    @transaction.atomic
    def update(self, novel, data):
        if "authors" in data:
            set_credits(NovelAuthor, data["authors"], novel=novel)
        if "genres" in data:
            novel.genres.set(data["genres"])
        if "status" in data:
            novel.status = data["status"]
            novel.save(update_fields=["status"])
        return novel


class ParagraphSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField()  # Not read-only: the editor makes the ID of a new paragraph.

    class Meta:
        model = Paragraph
        fields = ["id", "text"]


class ReaderParagraphSerializer(serializers.ModelSerializer):
    class Meta:
        model = Paragraph
        fields = ["id", "text", "comment_count"]


class ReaderChapterRowSerializer(serializers.ModelSerializer):
    class Meta:
        model = Chapter
        fields = ["number", "title", "published_at"]


class ReaderChapterSerializer(serializers.ModelSerializer):
    """What a reader sees. The four fields after the title are set by the view."""

    language = serializers.CharField()
    languages = serializers.ListField(child=serializers.CharField())
    previous = serializers.IntegerField(allow_null=True)
    next = serializers.IntegerField(allow_null=True)
    paragraphs = ReaderParagraphSerializer(many=True)

    class Meta:
        model = Chapter
        fields = ["id", "number", "title", "language", "languages", "previous", "next", "paragraphs"]


class ChapterRowSerializer(serializers.ModelSerializer):
    """A chapter in a list, without its text."""

    class Meta:
        model = Chapter
        fields = ["id", "number", "title", "state", "published_at", "updated_at"]
        read_only_fields = ["state", "published_at"]


class ChapterCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Chapter
        fields = ["number", "title"]
        extra_kwargs = {"number": {"required": False}}

    def validate_number(self, value):
        chapters = self.context["edition"].chapters
        if self.instance:
            chapters = chapters.exclude(pk=self.instance.pk)
        if chapters.filter(number=value).exists():
            raise serializers.ValidationError("This number is taken.", code="unique")
        return value


class ChapterSerializer(ChapterCreateSerializer):
    """A chapter with its text, for the owner."""

    updated_at = serializers.DateTimeField()
    paragraphs = ParagraphSerializer(many=True, max_length=5000)

    class Meta:
        model = Chapter
        fields = ["id", "edition", "number", "title", "state", "published_at", "updated_at", "paragraphs"]
        read_only_fields = ["edition", "state", "published_at"]
        extra_kwargs = {"title": {"required": True}}

    def validate_paragraphs(self, value):
        if not value and self.instance.state == Chapter.State.PUBLISHED:
            raise serializers.ValidationError("A published chapter needs text.", code="empty")
        return value

    def update(self, chapter, data):
        save_paragraphs(chapter, data["paragraphs"])
        chapter.number, chapter.title = data["number"], data["title"]
        chapter.save()
        return chapter
