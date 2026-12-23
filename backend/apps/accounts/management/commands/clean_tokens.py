from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import RefreshToken


class Command(BaseCommand):
    help = "Deletes refresh tokens that have expired. Run it once a day on the server."

    def handle(self, *args, **options):
        count, _ = RefreshToken.objects.filter(expires_at__lt=timezone.now()).delete()
        self.stdout.write(f"Deleted {count} old tokens.")
