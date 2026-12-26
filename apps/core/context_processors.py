from django.conf import settings
from django.core.cache import cache

CACHE_NAV = "nav:menus"


def menus():
    from apps.navigation.models import Menu

    data = cache.get(CACHE_NAV)
    if data is None:
        data = {}
        for menu in Menu.objects.filter(is_active=True).order_by("id"):
            data.setdefault(menu.location, menu.tree())
        cache.set(CACHE_NAV, data, 300)
    return data


def clear_public_caches():
    from apps.seo.middleware import clear_redirect_cache

    cache.delete(CACHE_NAV)
    cache.delete("site:socials")
    clear_redirect_cache()


def site_context(request):
    if request.path.startswith(("/static/", "/media/")):
        return {}
    if hasattr(request, "_site_template_context"):
        return request._site_template_context
    from apps.seo.models import SEOSettings
    from apps.settings_manager.models import FontFamily, SiteSettings, SocialLink, ThemeSettings

    theme = ThemeSettings.load()
    fonts = cache.get("theme:fonts")
    if fonts is None:
        fonts = list(FontFamily.objects.prefetch_related("files").filter(pk__in=[theme.font_family_id, theme.heading_font_family_id, theme.handwrite_font_family_id]))
        cache.set("theme:fonts", fonts, 300)
    socials = cache.get("site:socials")
    if socials is None:
        socials = list(SocialLink.objects.filter(is_active=True).select_related("custom_icon"))
        cache.set("site:socials", socials, 300)
    from apps.core.themes import active_theme, layout_for

    theme_key = active_theme(request)
    context = {
        "theme_key": theme_key,
        "theme_layout": layout_for(theme_key),
        "site": SiteSettings.load(),
        "theme": theme,
        "theme_vars": theme.css_variables(),
        "theme_fonts": fonts,
        "seo_settings": SEOSettings.load(),
        "social_links": socials,
        "menus": menus() if not request.path.startswith("/dashboard/") else {},
        "SITE_URL": settings.SITE_URL,
    }
    request._site_template_context = context
    return context
