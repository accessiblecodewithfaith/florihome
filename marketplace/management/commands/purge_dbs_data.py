from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from marketplace.models import ProviderProfile


class Command(BaseCommand):
    help = (
        "Delete stored DBS certificate photos, certificate numbers and dates of "
        "birth once the check has been verified for N days (default 180), or "
        "N days after a provider was rejected."
    )

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=180)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        cutoff = timezone.localdate() - timedelta(days=options["days"])
        candidates = ProviderProfile.objects.filter(
            Q(dbs_status=ProviderProfile.DbsStatus.VERIFIED, dbs_verified_at__lte=cutoff)
            | Q(approval_status=ProviderProfile.ApprovalStatus.REJECTED, updated_at__date__lte=cutoff)
        )
        count = 0
        for profile in candidates:
            if not (profile.dbs_certificate_photo or profile.dbs_certificate_number or profile.date_of_birth):
                continue
            count += 1
            if options["dry_run"]:
                continue
            if profile.dbs_certificate_photo:
                profile.dbs_certificate_photo.delete(save=False)
            profile.dbs_certificate_number = ""
            profile.date_of_birth = None
            profile.save(update_fields=["dbs_certificate_photo", "dbs_certificate_number", "date_of_birth"])
        label = "would be cleaned" if options["dry_run"] else "cleaned"
        self.stdout.write(self.style.SUCCESS(f"{count} profile(s) {label}."))