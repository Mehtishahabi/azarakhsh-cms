"""Cache-backed fixed-window rate limiting (works with Redis or local memory cache)."""
from django.core.cache import cache


def client_ip(request):
    # Only trust X-Forwarded-For's first hop when behind our own proxy (Nginx sets X-Real-IP).
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR", "0.0.0.0")


def hit(key, limit, window):
    """Register a hit. Returns True if the caller is still within the limit."""
    cache_key = f"rl:{key}"
    added = cache.add(cache_key, 1, window)
    if added:
        return True
    try:
        count = cache.incr(cache_key)
    except ValueError:
        cache.set(cache_key, 1, window)
        return True
    return count <= limit


def is_blocked(key, limit):
    return (cache.get(f"rl:{key}") or 0) >= limit


def reset(key):
    cache.delete(f"rl:{key}")
