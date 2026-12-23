"""Deletes an account. The rules are in docs/01, section 5.1."""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.core.images import replace_image

from .models import Profile, User


@transaction.atomic
def delete_account(user, remove_works):
    """Comments stay, without a name. Published works stay too, unless `remove_works` is true."""
    from apps.novels.models import Edition, EditionTranslator, NovelAuthor  # Here, because it needs our models.

    admins = User.objects.filter(is_superuser=True, is_active=True).exclude(pk=user.pk).order_by("pk")
    if user.is_superuser and not admins.exists():
        raise ValidationError({"non_field_errors": ["Nobody else could manage the site."]}, code="last_admin")

    # First the novels, as everywhere, so two changes at the same time cannot block each other.
    for edition in Edition.objects.filter(owner=user).select_related("novel"):
        if remove_works or edition.published_at is None:
            edition.delete_with_novel()
        else:
            admin = admins.first()
            if admin is None:
                raise ValidationError({"remove_works": ["Nobody can take over the works."]}, code="no_admin")
            Edition.objects.filter(pk=edition.pk).update(owner=admin)

    profile = Profile.objects.filter(user=user).first()
    user.delete()
    if profile is None:
        return
    # Somebody's work may still need the name. Then only the name stays.
    if any(model.objects.filter(profile=profile).exists() for model in [NovelAuthor, EditionTranslator]):
        Profile.objects.filter(pk=profile.pk).update(bio="")
        replace_image(profile, "avatar")
    else:
        Profile.objects.get(pk=profile.pk).delete()
