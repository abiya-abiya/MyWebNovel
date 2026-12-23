from django.db import transaction
from django.db.models import Exists, Max, OuterRef, Prefetch
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.generics import GenericAPIView, ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import Profile
from apps.accounts.throttles import CreateThrottle
from apps.core.permissions import IsVerified

from .models import Chapter, Edition, Genre, Language, Novel, Paragraph
from .serializers import (
    ChapterCreateSerializer,
    ChapterRowSerializer,
    ChapterSerializer,
    EditionCreateSerializer,
    EditionSerializer,
    EditionUpdateSerializer,
    GenreSerializer,
    LanguageSerializer,
    MyEditionSerializer,
    NovelCreateSerializer,
    NovelSerializer,
    NovelUpdateSerializer,
    WorkSerializer,
)


class LanguagePublished(APIException):
    status_code = 409
    default_code = "language_published"
    default_detail = "This novel already has a published edition in this language."


class ChapterChanged(APIException):
    status_code = 409
    default_code = "chapter_changed"
    default_detail = "The chapter was changed in another tab."


def with_editions(novels, editions):
    """Load the editions that this reader may see. Drafts must never get in here."""
    editions = editions.select_related("language").order_by("language_id")
    return novels.prefetch_related(Prefetch("editions", editions, to_attr="shown_editions"))


class LanguageListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = LanguageSerializer
    queryset = Language.objects.all()
    pagination_class = None


class GenreListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = GenreSerializer
    queryset = Genre.objects.all()
    pagination_class = None


class WorkListView(ListAPIView):
    """Published works of one person, as author or as translator."""

    permission_classes = [AllowAny]
    serializer_class = WorkSerializer
    queryset = Novel.objects.none()

    def get_queryset(self):
        profile = get_object_or_404(Profile, slug=self.kwargs["slug"])
        role = self.request.query_params.get("role", "author")
        editions = Edition.objects.published()
        if role == "author":
            novels = Novel.objects.published().filter(authors__profile=profile)
        elif role == "translator":
            editions = editions.filter(translators__profile=profile)
            novels = Novel.objects.filter(Exists(editions.filter(novel=OuterRef("pk"))))
        else:
            raise ValidationError({"role": ["Unknown role."]}, code="invalid_choice")
        return with_editions(novels, editions).order_by("-created_at", "-id")

    @extend_schema(parameters=[OpenApiParameter("role", str, enum=["author", "translator"])])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class NovelCreateView(GenericAPIView):
    permission_classes = [IsVerified]
    throttle_classes = [CreateThrottle]
    serializer_class = NovelCreateSerializer

    @extend_schema(responses={201: MyEditionSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(MyEditionSerializer(serializer.save(owner=request.user)).data, status=201)


class NovelView(GenericAPIView):
    serializer_class = NovelSerializer
    lookup_field = "slug"

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated()]

    def get_queryset(self):
        novels = Novel.objects.visible_to(self.request.user).select_related("original_language")
        novels = novels.prefetch_related("genres", "authors__profile")
        return with_editions(novels, Edition.objects.published())

    def get(self, request, slug):
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=NovelUpdateSerializer)
    def patch(self, request, slug):
        novel = self.get_object()
        if novel.created_by != request.user and not request.user.is_staff:
            raise PermissionDenied
        serializer = NovelUpdateSerializer(novel, request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return self.get(request, slug)


class EditionCreateView(GenericAPIView):
    """Add a translation, or the original text, to a novel."""

    permission_classes = [IsVerified]
    throttle_classes = [CreateThrottle]
    serializer_class = EditionCreateSerializer

    @extend_schema(responses={201: MyEditionSerializer})
    def post(self, request, slug):
        novel = get_object_or_404(Novel.objects.visible_to(request.user), slug=slug)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if novel.editions.published().filter(language=serializer.validated_data["language"]).exists():
            raise LanguagePublished
        edition = serializer.save(novel=novel, owner=request.user)
        return Response(MyEditionSerializer(edition).data, status=201)


class EditionView(RetrieveAPIView):
    """A published edition, for readers."""

    permission_classes = [AllowAny]
    serializer_class = EditionSerializer
    queryset = Edition.objects.published().select_related("language").prefetch_related("translators__profile")

    def get_object(self):
        return get_object_or_404(
            self.get_queryset(), novel__slug=self.kwargs["slug"], language__code=self.kwargs["lang"]
        )

    @extend_schema(operation_id="v1_novels_edition_retrieve")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class MyEditions:
    """The editions that this person may manage. Others get 404, so a draft stays a secret."""

    permission_classes = [IsAuthenticated]
    serializer_class = MyEditionSerializer
    queryset = Edition.objects.select_related("language", "novel").prefetch_related("translators__profile")


class MyEditionListView(MyEditions, ListAPIView):
    pagination_class = None

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user).order_by("-created_at", "-id")


class MyEditionView(MyEditions, RetrieveAPIView):
    def get_queryset(self):
        return super().get_queryset().managed_by(self.request.user)

    @extend_schema(request=EditionUpdateSerializer)
    def patch(self, request, pk):
        serializer = EditionUpdateSerializer(
            self.get_object(), request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return self.get(request, pk)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        edition = self.get_object()
        if edition.published_at:
            raise PermissionDenied(code="already_published")
        novel = edition.novel
        with transaction.atomic():
            edition.delete()
            # A novel always has an edition. Without the last one, nobody could open or delete it.
            if not novel.editions.exists():
                novel.delete()
        return Response(status=204)


class MyChapterListView(GenericAPIView):
    """All chapters of my edition, drafts too, without their text."""

    permission_classes = [IsAuthenticated]
    serializer_class = ChapterCreateSerializer
    queryset = Edition.objects.all()

    def get_queryset(self):
        return super().get_queryset().managed_by(self.request.user)

    @extend_schema(responses=ChapterRowSerializer(many=True))
    def get(self, request, pk):
        return Response(ChapterRowSerializer(self.get_object().chapters.all(), many=True).data)

    @extend_schema(responses={201: ChapterSerializer})
    @method_decorator(transaction.atomic)
    def post(self, request, pk):
        # The lock gives two new chapters at the same moment two different numbers.
        edition = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        serializer = self.get_serializer(data=request.data, context={"edition": edition})
        serializer.is_valid(raise_exception=True)
        if "number" not in serializer.validated_data:
            last = edition.chapters.aggregate(last=Max("number"))["last"]
            serializer.validated_data["number"] = 1 if last is None else last + 1
        return Response(ChapterSerializer(serializer.save(edition=edition)).data, status=201)


class MyChapter(GenericAPIView):
    """Base for one chapter that this person may manage. Others get 404."""

    permission_classes = [IsAuthenticated]
    serializer_class = ChapterSerializer
    queryset = Chapter.objects.all()

    def get_queryset(self):
        editions = Edition.objects.managed_by(self.request.user)
        shown = Paragraph.objects.filter(is_removed=False)
        return super().get_queryset().filter(edition__in=editions).prefetch_related(Prefetch("paragraphs", shown))

    def get_locked(self):
        """For changes: a second save waits here for the first one."""
        chapters = self.get_queryset().select_related("edition").select_for_update()
        return get_object_or_404(chapters, pk=self.kwargs["pk"])

    def answer(self):
        return Response(ChapterSerializer(self.get_object()).data)


class MyChapterView(MyChapter):
    def get(self, request, pk):
        return self.answer()

    @method_decorator(transaction.atomic)
    def put(self, request, pk):
        chapter = self.get_locked()
        serializer = self.get_serializer(chapter, request.data, context={"edition": chapter.edition})
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data["updated_at"] != chapter.updated_at:
            raise ChapterChanged
        serializer.save()
        return self.answer()

    @extend_schema(responses={204: None})
    @method_decorator(transaction.atomic)
    def delete(self, request, pk):
        chapter = self.get_locked()
        if chapter.published_at or chapter.state == Chapter.State.HIDDEN:
            raise PermissionDenied(code="already_published")
        chapter.delete()
        return Response(status=204)


# Without updated_at. It belongs to the text: if publishing changed it, a tab with old text would
# get a fresh stamp here, and could then overwrite the text of another tab.
STATE_FIELDS = ["state", "published_at"]


class PublishChapterView(MyChapter):
    """Readers see it only when the edition is published too."""

    @extend_schema(request=None)
    @method_decorator(transaction.atomic)
    def post(self, request, pk):
        chapter = self.get_locked()
        check_not_hidden(chapter)
        if not chapter.paragraphs.all():
            raise ValidationError({"paragraphs": ["Write something first."]}, code="empty")
        chapter.state = Chapter.State.PUBLISHED
        chapter.save(update_fields=STATE_FIELDS)
        return self.answer()


class UnpublishChapterView(MyChapter):
    @extend_schema(request=None)
    @method_decorator(transaction.atomic)
    def post(self, request, pk):
        chapter = self.get_locked()
        check_not_hidden(chapter)
        chapter.state = Chapter.State.DRAFT
        chapter.save(update_fields=STATE_FIELDS)
        return self.answer()


def check_not_hidden(chapter):
    # An admin hid it. The owner must not be able to bring it back.
    if chapter.state == Chapter.State.HIDDEN:
        raise PermissionDenied(code="hidden_by_admin")
