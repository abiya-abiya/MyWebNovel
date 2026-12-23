from django.db import transaction


@transaction.atomic
def merge_profiles(keep, remove):
    """Two profiles of one person become one, for example when an author registers later."""
    from apps.novels.models import EditionTranslator, NovelAuthor  # Here, because it needs our models.

    for model, work in [(NovelAuthor, "novel"), (EditionTranslator, "edition")]:
        credits = model.objects.filter(profile=remove)
        # Both names may stand on the same work. Then one of them is enough.
        credits.filter(**{f"{work}__in": model.objects.filter(profile=keep).values(work)}).delete()
        credits.update(profile=keep)
    remove.report_set.update(profile=keep)
    remove.delete()
