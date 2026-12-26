"""Scheduled publishing worker (run every minute via systemd timer / cron / docker 'scheduler' service).

Visibility itself is time-based (``.live()`` checks ``publish_at <= now``), so content appears on
time even between runs. This job finalizes bookkeeping (published_at), refreshes page snapshots,
clears caches and writes an audit entry when scheduled content goes live.
"""
from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.blog.models import Article
from apps.careers.models import CareerPosition
from apps.cms.models import Page, Project
from apps.core.models import Status
from apps.products.models import Product


class Command(BaseCommand):
    help = "Finalize content whose scheduled publish time has arrived."

    def handle(self, *args, **options):
        now = timezone.now()
        count = 0
        for model in (Page, Article, Product, Project, CareerPosition):
            due = model.objects.filter(status=Status.PUBLISHED, publish_at__lte=now).filter(published_at__isnull=True)
            for obj in due:
                obj.published_at = obj.publish_at
                obj.save(update_fields=["published_at"])
                AuditLog.objects.create(action=AuditLog.Action.PUBLISH, model_label=str(model._meta.verbose_name), object_id=str(obj.pk),
                                        object_repr=str(obj)[:250], username="scheduler", changes={"scheduled": obj.publish_at.isoformat()})
                count += 1
        if count:
            cache.clear()
        self.stdout.write(f"{count} scheduled item(s) finalized.")
