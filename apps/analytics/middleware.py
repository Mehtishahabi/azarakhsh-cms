import logging
import re

from django.db.models import F
from django.utils import timezone

from .models import DailyPageView

logger = logging.getLogger(__name__)
BOT_RE = re.compile(r"bot|crawl|spider|slurp|facebookexternalhit|preview|monitor|curl|wget|python-requests|headless", re.I)
EXCLUDED_PREFIXES = ("/dashboard/", "/admin/", "/static/", "/media/", "/accounts/", "/preview/", "/private/")


class PageViewMiddleware:
    """Counts successful public HTML GETs; excludes staff, bots and admin paths."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            if self.should_count(request, response):
                self.record(request.path, getattr(request, "analytics_type", ""))
        except Exception:  # analytics must never break a page
            logger.exception("page view recording failed")
        return response

    @staticmethod
    def should_count(request, response):
        if request.method != "GET" or response.status_code != 200:
            return False
        if not response.get("Content-Type", "").startswith("text/html"):
            return False
        if request.path.startswith(EXCLUDED_PREFIXES):
            return False
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and user.is_staff:
            return False
        if request.headers.get("DNT") == "1" or request.headers.get("Sec-GPC") == "1":
            return False
        return not BOT_RE.search(request.headers.get("User-Agent", "") or "bot")

    @staticmethod
    def record(path, content_type):
        today = timezone.localdate()
        updated = DailyPageView.objects.filter(date=today, path=path[:400]).update(views=F("views") + 1)
        if not updated:
            obj, created = DailyPageView.objects.get_or_create(date=today, path=path[:400], defaults={"views": 1, "content_type": content_type})
            if not created:
                DailyPageView.objects.filter(pk=obj.pk).update(views=F("views") + 1)
