from django import template

from apps.cms.models import ListingHero

register = template.Library()


@register.inclusion_tag("components/page_hero_switch.html", takes_context=True)
def page_hero(context, heading, sub="", obj=None, listing=None):
    """Header for any public page. Resolution: object setting → listing (ListingHero) setting → classic.

    Media falls back the same way; product categories also fall back to their own video/image.
    """
    listing_obj = ListingHero.objects.select_related("hero_media", "hero_mobile_media").filter(key=listing).first() if listing else None
    style, source = "classic", None
    for candidate in (obj, listing_obj):
        if candidate is not None and getattr(candidate, "hero_style", "") not in ("", "default"):
            style, source = candidate.hero_style, candidate
            break
    media = mobile = None
    for candidate in (source, obj, listing_obj):
        if candidate is not None and getattr(candidate, "hero_media", None):
            media, mobile = candidate.hero_media, candidate.hero_mobile_media
            break
    if media is None and obj is not None:
        media = getattr(obj, "video", None) or getattr(obj, "image", None)
    if listing_obj and obj is None:
        heading = listing_obj.title or heading
        sub = listing_obj.subtitle or sub
    return {
        "style": style, "heading": heading, "sub": sub, "media": media, "mobile": mobile,
        "height": getattr(source, "hero_height", "") or "medium", "seo": context.get("seo"), "request": context.get("request"),
    }
