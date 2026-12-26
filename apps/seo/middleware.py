from django.core.cache import cache
from django.db.models import F
from django.http import HttpResponsePermanentRedirect, HttpResponseRedirect

from .models import RedirectRule

CACHE_KEY = "seo:redirects"


def redirect_map():
    data = cache.get(CACHE_KEY)
    if data is None:
        data = {r.old_path: (r.pk, r.new_url, r.redirect_type) for r in RedirectRule.objects.filter(is_active=True)}
        cache.set(CACHE_KEY, data, 300)
    return data


def clear_redirect_cache():
    cache.delete(CACHE_KEY)


class RedirectMiddleware:
    """Applies admin-defined redirects only when the original URL would 404."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code != 404:
            return response
        rule = redirect_map().get(request.path)
        if not rule:
            return response
        pk, target, code = rule
        RedirectRule.objects.filter(pk=pk).update(hits=F("hits") + 1)
        cls = HttpResponsePermanentRedirect if code == 301 else HttpResponseRedirect
        return cls(target)
