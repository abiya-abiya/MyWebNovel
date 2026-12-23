from itertools import batched

from celery import shared_task

from apps.novels.models import Chapter

from .models import LibraryItem, Notification


@shared_task
def notify_new_chapter(chapter_id):
    """Tell everybody who follows the edition. It is safe to run it twice."""
    # The chapter may have been hidden while the job waited in the queue.
    chapter = Chapter.objects.readable().select_related("edition").filter(pk=chapter_id).first()
    if chapter is None:
        return
    followers = LibraryItem.objects.filter(edition=chapter.edition, notify=True).exclude(user=chapter.edition.owner)
    for user_ids in batched(followers.values_list("user_id", flat=True).iterator(1000), 1000):
        Notification.objects.bulk_create(
            [
                Notification(type="new_chapter", user_id=user_id, edition=chapter.edition, chapter=chapter)
                for user_id in user_ids
            ],
            ignore_conflicts=True,  # The database refuses a second notice for the same chapter.
        )
