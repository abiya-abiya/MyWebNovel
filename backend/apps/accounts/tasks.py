from celery import shared_task

from . import emails
from .models import User


# When the email service does not answer, Celery tries again after 30 seconds, 1 minute, 2 minutes and so on.
@shared_task(autoretry_for=(OSError,), retry_backoff=30, retry_backoff_max=3600, max_retries=6)
def send_email(kind, user_id, **values):
    user = User.objects.filter(pk=user_id).first()
    if user:  # The account may be deleted while the email waits.
        emails.send_now(kind, user, **values)
