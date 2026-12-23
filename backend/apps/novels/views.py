from django.db import transaction
from django.db.models import Exists, F, Max, Min, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.generics import GenericAPIView, ListAPIView, RetrieveAPIView
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import Profile
from apps.accounts.throttles import CreateThrottle, UploadThrottle
from apps.core.permissions import IsVerified
from apps.core.search import loose_pattern
from apps.core.slugs import to_slug
from apps.core.views import ImageView

from . import proofs, review
from .models import Chapter, Edition, Genre, Language, Novel, NovelAuthor, Paragraph
from .serializers import (
    CatalogueFilterSerializer,
    CatalogueSerializer,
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
    ReaderChapterRowSerializer,
    ReaderChapterSerializer,
    WorkSerializer,
    check_not_locked,
)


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


class NovelListView(ListAPIView):
    """The public catalogue. A verified user can add a novel."""

    throttle_classes = [CreateThrottle]
    serializer_class = CatalogueSerializer
    queryset = Novel.objects.all()

    def get_permissions(self):
        return [IsVerified()] if self.request.method == "POST" else [AllowAny()]

    def get_queryset(self):
        filters = CatalogueFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        search, genre, language, status, sort = filters.validated_data.values()

        # Exists and not a join, so a novel never comes twice. And only from published editions:
        # a search must not show that a draft exists.
        editions = Edition.objects.published().filter(novel=OuterRef("pk"))
        novels = Novel.objects.published().with_dates()
        if language:
            novels = novels.filter(Exists(editions.filter(language__code=language)))
        if genre:
            novels = novels.filter(genres__slug=genre)
        if status:
            novels = novels.filter(status=status)
        if pattern := loose_pattern(search):
            by_name = Q(profile__display_name__iregex=pattern)
            if slug := to_slug(search):
                by_name |= Q(profile__slug__icontains=slug)  # A Russian name, written in Latin letters.
            novels = novels.filter(
                Q(original_title__iregex=pattern)
                | Exists(editions.filter(title__iregex=pattern))
                | Exists(NovelAuthor.objects.filter(by_name, novel=OuterRef("pk")))
            )
        order = {
            "new": F("first_published").desc(),
            "updated": F("last_chapter").desc(nulls_last=True),
            "likes": F("like_count").desc(),
        }
        novels = novels.prefetch_related("authors__profile").order_by(order[sort], "-pk")
        return with_editions(novels, Edition.objects.published())

    @extend_schema(parameters=[CatalogueFilterSerializer])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(request=NovelCreateSerializer, responses={201: MyEditionSerializer})
    def post(self, request):
        serializer = NovelCreateSerializer(data=request.data, context={"request": request})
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
    @method_decorator(transaction.atomic)
    def patch(self, request, slug):
        novel = self.get_object()
        # The authors must not change while an edition is being sent or published.
        Novel.objects.select_for_update().get(pk=novel.pk)
        if novel.created_by != request.user and not request.user.is_staff:
            raise PermissionDenied
        serializer = NovelUpdateSerializer(novel, request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return self.get(request, slug)


class CoverView(ImageView):
    field = "cover"
    size = (600, 900)

    def get_object(self):
        novel = get_object_or_404(Novel.objects.visible_to(self.request.user), slug=self.kwargs["slug"])
        if novel.created_by != self.request.user and not self.request.user.is_staff:
            raise PermissionDenied
        return novel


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
            raise review.LanguagePublished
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


class ReaderChapterListView(ListAPIView):
    """All chapters that readers can open, without their text."""

    permission_classes = [AllowAny]
    serializer_class = ReaderChapterRowSerializer
    queryset = Chapter.objects.none()
    pagination_class = None

    def get_queryset(self):
        editions = Edition.objects.published()
        edition = get_object_or_404(editions, novel__slug=self.kwargs["slug"], language__code=self.kwargs["lang"])
        return edition.chapters.readable()


class ReaderChapterView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = ReaderChapterSerializer
    queryset = Chapter.objects.none()

    def get(self, request, slug, lang, number):
        in_novel = Chapter.objects.readable().filter(edition__novel__slug=slug)
        in_edition = in_novel.filter(edition__language__code=lang)
        chapter = get_object_or_404(in_edition, number=number)
        around = in_edition.aggregate(
            previous=Max("number", filter=Q(number__lt=number)), next=Min("number", filter=Q(number__gt=number))
        )
        same_number = in_novel.filter(number=number).order_by("edition__language_id")
        answer = {
            "id": chapter.pk,
            "number": number,
            "title": chapter.title,
            "language": lang,
            "languages": same_number.values_list("edition__language__code", flat=True),
            "paragraphs": chapter.paragraphs.filter(is_removed=False),
            **around,
        }
        return Response(self.get_serializer(answer).data)


class MyEditions:
    """The editions that this person may manage. Others get 404, so a draft stays a secret."""

    permission_classes = [IsAuthenticated]
    serializer_class = MyEditionSerializer
    queryset = Edition.objects.select_related("language", "novel").prefetch_related("translators__profile")


class MyEditionListView(MyEditions, ListAPIView):
    pagination_class = None

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user).order_by("-created_at", "-id")


class MyEdition(MyEditions, GenericAPIView):
    """Base for one edition that this person may manage."""

    def get_queryset(self):
        return super().get_queryset().managed_by(self.request.user)

    def get_locked(self):
        """For changes: nobody can send or publish the edition until this change is saved."""
        return get_object_or_404(self.get_queryset().select_for_update(of=["self"]), pk=self.kwargs["pk"])

    def answer(self):
        return Response(MyEditionSerializer(self.get_object()).data)


class MyEditionView(MyEdition):
    def get(self, request, pk):
        return self.answer()

    @extend_schema(request=EditionUpdateSerializer)
    @method_decorator(transaction.atomic)
    def patch(self, request, pk):
        serializer = EditionUpdateSerializer(
            self.get_locked(), request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return self.answer()

    @extend_schema(responses={204: None})
    @method_decorator(transaction.atomic)
    def delete(self, request, pk):
        edition = self.get_locked()
        if edition.published_at:
            raise PermissionDenied(code="already_published")
        edition.delete_with_novel()
        return Response(status=204)


class SubmitEditionView(MyEdition):
    """Send the edition to the admins for review."""

    permission_classes = [IsVerified]

    @extend_schema(request=None)
    def post(self, request, pk):
        review.move(self.get_object().pk, Edition.State.PENDING, review.OWNER_MOVES)
        return self.answer()


class ProofView(MyEdition):
    """The proof of the permission. Only the owner and the admins can open it."""

    parser_classes = [MultiPartParser]
    throttle_classes = [UploadThrottle]

    @extend_schema(responses={(200, "application/octet-stream"): OpenApiTypes.BINARY})
    def get(self, request, pk):
        return proofs.download(self.get_object())

    @extend_schema(
        request={"multipart/form-data": inline_serializer("Proof", {"rights_proof": serializers.FileField()})}
    )
    def put(self, request, pk):
        self.get_object()  # Strangers get 404 before we read their file.
        # The file arrives here. It must be before the lock: a slow upload would block the edition.
        file = request.FILES.get("rights_proof")
        name = proofs.new_name(file)
        with transaction.atomic():
            edition = self.get_locked()
            check_not_locked(Edition.objects.filter(pk=pk), request.user)
            old = edition.rights_proof.name
            edition.rights_proof.save(name, file, save=False)
            edition.save(update_fields=["rights_proof"])
            if old:
                transaction.on_commit(lambda: edition.rights_proof.storage.delete(old))
        return self.answer()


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
