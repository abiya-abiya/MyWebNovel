"""Sending an edition for review, and the decision of an admin. The table is in docs/02, section 3."""

from django.db import transaction
from rest_framework.exceptions import APIException, ErrorDetail, ValidationError

from apps.accounts import emails
from apps.community.models import Notification

from .models import Chapter, Edition, Novel, Paragraph

State = Edition.State

OWNER_MOVES = {(State.DRAFT, State.PENDING), (State.REJECTED, State.PENDING)}
ADMIN_MOVES = {
    (State.PENDING, State.PUBLISHED),
    (State.PENDING, State.REJECTED),
    (State.PUBLISHED, State.HIDDEN),
    (State.HIDDEN, State.PUBLISHED),
}


class WrongState(APIException):
    status_code = 409
    default_code = "wrong_state"
    default_detail = "This is not possible now. Somebody may have changed the state a moment ago."


class LanguagePublished(APIException):
    status_code = 409
    default_code = "language_published"
    default_detail = "This novel already has a published edition in this language."


@transaction.atomic
def move(pk, new_state, allowed, reason=""):
    """The only way to change the state of an edition."""
    # The lock on the novel also stops two editions in one language, and a change of its authors.
    Novel.objects.select_for_update(of=["self"]).filter(editions=pk).first()
    edition = Edition.objects.select_for_update().filter(pk=pk).first()
    if edition is None or (edition.state, new_state) not in allowed:
        raise WrongState
    old_state = edition.state

    if new_state in [State.PENDING, State.PUBLISHED]:
        # Again before publishing: the owner may have deleted the chapters while the edition waited.
        check_ready(edition)
    if new_state == State.REJECTED:
        reason = reason.strip()
        if not reason:
            raise ValidationError({"reason": ["Write a reason. The owner will read it."]}, code="required")
        edition.rejection_reason = reason[:2000]
    if new_state == State.PUBLISHED:
        edition.rejection_reason = ""

    edition.state = new_state
    edition.save(update_fields=["state", "rejection_reason", "published_at"])
    if old_state == State.PENDING:
        kind = "edition_approved" if new_state == State.PUBLISHED else "edition_rejected"
        Notification.objects.create(user=edition.owner, edition=edition, type=kind)
        transaction.on_commit(lambda: emails.send_review_result(edition))
    return edition


def check_ready(edition):
    problems = {}
    if edition.rights_basis == Edition.RightsBasis.NOT_CONFIRMED:
        problems["rights_basis"] = [ErrorDetail("The rights are not confirmed.", code="not_confirmed")]
    if edition.rights_basis == Edition.RightsBasis.PERMISSION and not edition.rights_proof:
        problems["rights_proof"] = [ErrorDetail("The proof of the permission is missing.", code="required")]
    chapters = edition.chapters.exclude(state=Chapter.State.HIDDEN)
    if not Paragraph.objects.filter(chapter__in=chapters, is_removed=False).exists():
        problems["chapters"] = [ErrorDetail("There is no chapter with text.", code="empty")]
    if problems:
        raise ValidationError(problems)
    others = Edition.objects.published().filter(novel=edition.novel_id, language=edition.language_id)
    if others.exclude(pk=edition.pk).exists():
        raise LanguagePublished
