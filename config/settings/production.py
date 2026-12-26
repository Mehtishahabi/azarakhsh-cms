from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False
if not ALLOWED_HOSTS:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must be set in production.")
if SECRET_KEY in ("", "CHANGE_ME") or len(SECRET_KEY) < 40:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be a long random value in production.")

SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)  # noqa: F405
# Container healthchecks hit plain HTTP on localhost.
SECURE_REDIRECT_EXEMPT = [r"^health/$"]
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=True)  # noqa: F405
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=True)  # noqa: F405
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31536000)  # noqa: F405
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)  # noqa: F405
USE_X_FORWARDED_HOST = env.bool("USE_X_FORWARDED_HOST", default=False)  # noqa: F405

if env.bool("VERCEL", default=False):  # noqa: F405
    # Vercel's Python runtime has no collectstatic step: WhiteNoise serves straight from the static dirs.
    WHITENOISE_USE_FINDERS = True
    WHITENOISE_AUTOREFRESH = False
    STORAGES["staticfiles"] = {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}  # noqa: F405
else:
    STORAGES["staticfiles"] = {  # noqa: F405
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    }

LOG_DIR = env("LOG_DIR", default="")  # noqa: F405
if LOG_DIR:
    LOGGING["handlers"]["file"] = {  # noqa: F405
        "class": "logging.handlers.RotatingFileHandler",
        "filename": f"{LOG_DIR}/django.log",
        "maxBytes": 10 * 1024 * 1024,
        "backupCount": 5,
        "formatter": "simple",
    }
    LOGGING["root"]["handlers"].append("file")  # noqa: F405
    LOGGING["loggers"]["django.request"]["handlers"].append("file")  # noqa: F405

# W019: SAMEORIGIN (not DENY) is required by the dashboard's device-preview iframe.
# W021: HSTS preload is an explicit opt-in via SECURE_HSTS_PRELOAD once the domain is ready.
SILENCED_SYSTEM_CHECKS = ["security.W019", "security.W021"]
