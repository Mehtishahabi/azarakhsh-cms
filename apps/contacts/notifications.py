"""Admin notifications. Submissions are saved before sending; mail failure never loses data."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse

logger = logging.getLogger(__name__)


def notify_admins(submission, title, dashboard_url_name):
    from apps.settings_manager.models import SiteSettings

    recipients = SiteSettings.load().notification_recipients()
    if not recipients:
        return False
    link = settings.SITE_URL + reverse(dashboard_url_name, args=[submission.pk])
    body = f"{title}\n\nفرستنده: {getattr(submission, 'full_name', '')}\nتاریخ: {submission.created_at:%Y-%m-%d %H:%M}\n\nمشاهده در پنل مدیریت:\n{link}\n"
    try:
        send_mail(f"[{SiteSettings.load().site_name_fa}] {title}", body, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=False)
    except Exception:
        logger.exception("notification email failed for %s #%s", submission._meta.label, submission.pk)
        return False
    type(submission).objects.filter(pk=submission.pk).update(notification_sent=True)
    return True
