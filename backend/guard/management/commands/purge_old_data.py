from datetime import timedelta

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from guard.models import Download, Scan


class Command(BaseCommand):
    help = (
        "Delete data that has passed its retention period, as promised in the Privacy Policy. "
        "Run once a day (cron / scheduled task)."
    )

    def handle(self, *args, **options):
        now = timezone.now()

        # Scans nobody signed in to claim (and old scans from before accounts existed)
        scan_cutoff = now - timedelta(days=settings.ANON_SCAN_RETENTION_DAYS)
        _, per_model = Scan.objects.filter(user__isnull=True, scanned_at__lt=scan_cutoff).delete()
        scans = per_model.get("guard.Scan", 0)

        # The download log
        log_cutoff = now - timedelta(days=settings.DOWNLOAD_LOG_RETENTION_DAYS)
        _, per_model = Download.objects.filter(downloaded_at__lt=log_cutoff).delete()
        downloads = per_model.get("guard.Download", 0)

        call_command("clearsessions")   # expired login/session rows

        self.stdout.write(self.style.SUCCESS(
            f"Deleted {scans} anonymous scan(s) older than {settings.ANON_SCAN_RETENTION_DAYS} days "
            f"and {downloads} download log row(s) older than {settings.DOWNLOAD_LOG_RETENTION_DAYS} days."
        ))
