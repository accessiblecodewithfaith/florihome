from django.core.management.base import BaseCommand
from django.utils import timezone

from marketplace.models import ProviderProfile


class Command(BaseCommand):
    help = "Mark providers whose DBS has passed its expiry date as EXPIRED."

    def handle(self, *args, **options):
        today = timezone.localdate()
        count = ProviderProfile.objects.filter(
            dbs_status=ProviderProfile.DbsStatus.VERIFIED,
            dbs_expires_at__lt=today,
        ).update(dbs_status=ProviderProfile.DbsStatus.EXPIRED)
        self.stdout.write(self.style.SUCCESS(f"{count} provider(s) marked as expired."))