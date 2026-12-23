from django.db import transaction
from django.db.models import BooleanField, Count, Exists, IntegerField, Max, OuterRef, Q, Subquery, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.core.permissions import IsVerified
from apps.novels.models import Chapter, Edition, Novel, Paragraph

from .models import (
    IS_VISIBLE,
    Comment,
    CommentLike,
    LibraryItem,
    NovelLike,
    Notification,
    count_comment,
)
from .serializers import (
    CommentEditSerializer,
    CommentSerializer,
    CommentWriteSerializer,
    LibraryItemSerializer,
    LibraryWriteSerializer,
    LikeSerializer,
    MineSerializer,
    NotificationSerializer,
    ReadSerializer,
    ReportSerializer,
    UnreadSerializer,
)


class CommentThrottle(UserRateThrottle):
    """A speed limit against bots. There is no limit on how many comments a person writes."""

    scope = "comment"

    def allow_request(self, request, view):
        return request.method == "GET" or super().allow_request(request, view)


class LikeThrottle(UserRateThrottle):
    scope = "like"


class ReportThrottle(UserRateThrottle):
    scope = "report"


def for_panel(comments, user):
    replies = Comment.objects.visible().filter(parent=OuterRef("pk")).order_by()
    reply_count = replies.values("parent").annotate(count=Count("pk")).values("count")
    mine = CommentLike.objects.filter(target=OuterRef("pk"), user=user.pk)
    return comments.select_related("user__profile").annotate(
        reply_count=Coalesce(Subquery(reply_count, output_field=IntegerField()), 0),
        is_liked=Exists(mine) if user.is_authenticated else Value(False, output_field=BooleanField()),
    )


class CommentListView(ListAPIView):
    """Comments of one paragraph, newest first."""

    serializer_class = CommentSerializer
    throttle_classes = [CommentThrottle]
    queryset = Comment.objects.none()

    def get_permissions(self):
        return [IsVerified()] if self.request.method == "POST" else [AllowAny()]

    def get_queryset(self):
        paragraph = get_object_or_404(Paragraph.objects.readable(), pk=self.kwargs["pk"])
        comments = for_panel(paragraph.comments.filter(parent=None), self.request.user)
        # A comment that is gone keeps its place while it has answers.
        return comments.filter(IS_VISIBLE | Q(reply_count__gt=0)).order_by("-created_at", "-pk")

    @extend_schema(request=CommentWriteSerializer, responses={201: CommentSerializer})
    def post(self, request, pk):
        serializer = CommentWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        parent_id = serializer.validated_data["parent"]
        with transaction.atomic():
            # The lock: the author of the chapter may delete this paragraph at the same moment.
            paragraphs = Paragraph.objects.readable().select_for_update(of=["self"], no_key=True)
            paragraph = get_object_or_404(paragraphs, pk=pk)
            parent = None
            if parent_id is not None:
                parent = paragraph.comments.visible().filter(pk=parent_id, parent=None).first()
                if parent is None:
                    raise ValidationError({"parent": ["Not found."]}, code="does_not_exist")
            comment = Comment.objects.create(
                paragraph=paragraph, user=request.user, parent=parent, body=serializer.validated_data["body"]
            )
            count_comment(paragraph.pk, 1)
            if parent and parent.user and parent.user != request.user:
                Notification.objects.create(
                    user=parent.user, type="comment_reply", comment=comment, chapter=paragraph.chapter,
                    edition=paragraph.chapter.edition,
                )  # fmt: skip
        comment = for_panel(Comment.objects.filter(pk=comment.pk), request.user).get()
        return Response(self.get_serializer(comment).data, status=201)


class ReplyListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CommentSerializer
    queryset = Comment.objects.none()

    def get_queryset(self):
        replies = Comment.objects.readable().filter(parent=self.kwargs["pk"])
        return for_panel(replies, self.request.user).order_by("created_at", "pk")


class CommentView(GenericAPIView):
    """Edit or delete my own comment. For other people's comments the answer is 404."""

    permission_classes = [IsAuthenticated]
    serializer_class = CommentSerializer
    queryset = Comment.objects.all()

    def get_queryset(self):
        return for_panel(super().get_queryset().visible().filter(user=self.request.user), self.request.user)

    @extend_schema(request=CommentEditSerializer)
    def patch(self, request, pk):
        comment = self.get_object()
        serializer = CommentEditSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment.body, comment.edited_at = serializer.validated_data["body"], timezone.now()
        comment.save(update_fields=["body", "edited_at"])
        return Response(self.get_serializer(comment).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        self.get_object().set_visibility(is_deleted=True)
        return Response(status=204)


class LikeView(APIView):
    """Base: PUT likes, DELETE takes the like back. Doing it twice changes nothing."""

    permission_classes = [IsVerified]
    throttle_classes = [LikeThrottle]
    model = None

    def get_target(self):
        """The row, locked: two clicks at the same moment must not count twice."""
        raise NotImplementedError

    def answer(self, target, is_liked):
        target.refresh_from_db(fields=["like_count"])
        return Response(LikeSerializer({"is_liked": is_liked, "like_count": target.like_count}).data)

    @extend_schema(request=None, responses=LikeSerializer)
    @method_decorator(transaction.atomic)
    def put(self, request, **kwargs):
        target = self.get_target()
        self.model.objects.get_or_create(user=request.user, target=target)
        return self.answer(target, True)

    @extend_schema(responses=LikeSerializer)
    @method_decorator(transaction.atomic)
    def delete(self, request, **kwargs):
        target = self.get_target()
        self.model.objects.filter(user=request.user, target=target).delete()
        return self.answer(target, False)


class CommentLikeView(LikeView):
    model = CommentLike

    def get_target(self):
        comments = Comment.objects.readable().select_for_update(of=["self"], no_key=True)
        return get_object_or_404(comments, pk=self.kwargs["pk"])


class NovelLikeView(LikeView):
    model = NovelLike

    def get_target(self):
        novels = Novel.objects.published().select_for_update(no_key=True)
        return get_object_or_404(novels, slug=self.kwargs["slug"])


class MineView(APIView):
    """Did I like this novel, and where did I stop reading? Pages are built for guests, so the browser asks this."""

    @extend_schema(responses=MineSerializer)
    def get(self, request, slug):
        novel = get_object_or_404(Novel.objects.published(), slug=slug)
        item = LibraryItem.objects.filter(user=request.user, novel=novel).select_related("edition__language").first()
        is_liked = NovelLike.objects.filter(user=request.user, target=novel).exists()
        return Response(MineSerializer({"is_liked": is_liked, "library": item}).data)


class LibraryView(ListAPIView):
    """My saved novels. The one that I opened last comes first."""

    serializer_class = LibraryItemSerializer
    queryset = LibraryItem.objects.none()

    def get_queryset(self):
        chapters = Chapter.objects.readable().filter(edition=OuterRef("edition")).order_by()
        newest = chapters.values("edition").annotate(last=Max("number")).values("last")
        items = LibraryItem.objects.filter(user=self.request.user, edition__in=Edition.objects.published())
        items = items.select_related("novel", "edition__language").annotate(last_published=Subquery(newest))
        return items.order_by("-updated_at", "-pk")


class LibraryItemView(APIView):
    permission_classes = [IsVerified]

    def save(self, request, slug, *, partial):
        serializer = LibraryWriteSerializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        novel = get_object_or_404(Novel.objects.published(), slug=slug)
        if "language" in data:
            edition = novel.editions.published().filter(language__code=data.pop("language")).first()
            if edition is None:
                raise ValidationError({"language": ["Not found."]}, code="does_not_exist")
            data["edition"] = edition
        if partial:
            item = get_object_or_404(LibraryItem, user=request.user, novel=novel)
            for name, value in data.items():
                setattr(item, name, value)
            item.save(update_fields=[*data, "updated_at"])
        else:
            LibraryItem.objects.update_or_create(user=request.user, novel=novel, defaults=data)
        return MineView().get(request, slug)

    @extend_schema(request=LibraryWriteSerializer, responses=MineSerializer)
    def put(self, request, slug):
        return self.save(request, slug, partial=False)

    @extend_schema(request=LibraryWriteSerializer, responses=MineSerializer)
    def patch(self, request, slug):
        return self.save(request, slug, partial=True)

    @extend_schema(responses={204: None})
    def delete(self, request, slug):
        LibraryItem.objects.filter(user=request.user, novel__slug=slug).delete()
        return Response(status=204)


class NotificationListView(ListAPIView):
    serializer_class = NotificationSerializer
    queryset = Notification.objects.none()

    def get_queryset(self):
        mine = Notification.objects.shown().filter(user=self.request.user)
        related = ["edition__novel", "edition__language", "chapter", "comment__user__profile"]
        return mine.select_related(*related).order_by("-created_at", "-pk")


class UnreadCountView(APIView):
    @extend_schema(responses=UnreadSerializer)
    def get(self, request):
        return Response({"count": Notification.objects.shown().filter(user=request.user, read_at=None).count()})


class ReadView(APIView):
    @extend_schema(request=ReadSerializer, responses={204: None})
    def post(self, request):
        serializer = ReadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        notices = Notification.objects.filter(user=request.user, read_at=None)
        if "ids" in serializer.validated_data:
            notices = notices.filter(pk__in=serializer.validated_data["ids"])
        notices.update(read_at=timezone.now())
        return Response(status=204)


class ReportView(GenericAPIView):
    permission_classes = [AllowAny]
    throttle_classes = [ReportThrottle]
    serializer_class = ReportSerializer

    @extend_schema(responses={204: None})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(reporter=request.user if request.user.is_authenticated else None)
        return Response(status=204)
