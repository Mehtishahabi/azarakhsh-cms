"""Public layout themes. The DB stores only a key; templates/static files come from this fixed map."""

DEFAULT_THEME = "n3"

THEMES = {
    "n3": {
        "label": "n3 (طرح فعلی)",
        "description": "طرح پیش‌فرض فعلی سایت با هدر قرمز/رنگ اصلی و بخش‌های مرجع.",
        "layout": "frontend/base_n3.html",
    },
    "cinematic": {
        "label": "هورشید سینمایی",
        "description": "صفحه اصلی تمام‌عرض با ویدیو، هدر شفاف و حرکت نرم هنگام اسکرول.",
        "layout": "themes/cinematic/base.html",
    },
}

THEME_CHOICES = [(k, v["label"]) for k, v in THEMES.items()]


def resolve(key):
    """Unknown or tampered values always fall back to the default theme."""
    return key if key in THEMES else DEFAULT_THEME


def active_theme(request=None):
    from apps.settings_manager.models import ThemeSettings

    override = getattr(request, "theme_preview", None) if request is not None else None
    if override:
        return resolve(override)
    return resolve(ThemeSettings.load().site_theme)


def layout_for(key):
    return THEMES[resolve(key)]["layout"]
