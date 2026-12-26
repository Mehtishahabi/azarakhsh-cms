"""Deletes form submissions (and private resume files) older than PERSONAL_DATA_RETENTION_DAYS."""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.careers.models import CareerApplication
from apps.contacts.models import ContactSubmission, CooperationRequest


class Command(BaseCommand):
    help = "Apply the personal-data retention policy."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, dry_run=False, **options):
        cutoff = timezone.now() - timedelta(days=settings.PERSONAL_DATA_RETENTION_DAYS)
        total = 0
        for model in (ContactSubmission, CooperationRequest, CareerApplication):
            qs = model.objects.filter(created_at__lt=cutoff)
            n = qs.count()
            total += n
            if not dry_run:
                for obj in qs.iterator():
                    obj.delete()  # CareerApplication.delete removes the private file too
            self.stdout.write(f"{model._meta.verbose_name_plural}: {n}")
        self.stdout.write(self.style.SUCCESS(f"{'Would delete' if dry_run else 'Deleted'} {total} record(s) older than {cutoff:%Y-%m-%d}."))
