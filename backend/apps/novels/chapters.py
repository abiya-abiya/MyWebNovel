"""Saves the text of a chapter without losing comments. The rules are in docs/02, section 4."""

from django.db.models import Exists, OuterRef
from rest_framework.serializers import ValidationError

from apps.community.models import Comment

from .models import Paragraph


def save_paragraphs(chapter, items):
    """Make the chapter contain exactly these paragraphs, in this order.

    Call it in a transaction, with the chapter row locked.
    `items` is a list of {"id": UUID, "text": str}.
    """
    ids = [item["id"] for item in items]
    if len(set(ids)) != len(ids):
        raise ValidationError({"paragraphs": ["The same ID twice."]}, code="unique")
    # Without this check, an author could change the text of another author.
    if Paragraph.objects.filter(id__in=ids).exclude(chapter=chapter).exists():
        raise ValidationError({"paragraphs": ["This ID belongs to another chapter."]}, code="wrong_chapter")

    # Not chapter.paragraphs.all(): that one may be loaded already, without the removed paragraphs.
    # The lock: nobody can add a comment to a paragraph while we decide to delete it.
    everything = Paragraph.objects.filter(chapter=chapter)
    old = {paragraph.id: paragraph for paragraph in everything.order_by("pk").select_for_update()}
    new, changed = [], []
    for position, item in enumerate(items):
        paragraph = old.pop(item["id"], None)
        if paragraph is None:
            new.append(Paragraph(chapter=chapter, position=position, **item))
        elif (paragraph.position, paragraph.text, paragraph.is_removed) != (position, item["text"], False):
            # A removed paragraph can come back, when the author presses "undo".
            paragraph.position, paragraph.text, paragraph.is_removed = position, item["text"], False
            changed.append(paragraph)
    Paragraph.objects.bulk_create(new)
    Paragraph.objects.bulk_update(changed, ["position", "text", "is_removed"], batch_size=500)

    # What is left in `old` was deleted by the author.
    gone = everything.filter(id__in=old)
    # Not comment_count: it leaves out hidden comments, and those must stay for the admins.
    gone.filter(~Exists(Comment.objects.filter(paragraph=OuterRef("pk")))).delete()
    gone.update(is_removed=True)
