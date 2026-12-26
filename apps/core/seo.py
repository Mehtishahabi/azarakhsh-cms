"""Builds page metadata (title, description, robots, canonical, OG/Twitter, JSON-LD) for templates."""
import json

from django.conf import settings
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe


def absolute(url):
    if not url:
        return ""
    return url if url.startswith("http") else settings.SITE_URL + url


def jsonld(data):
    """JSON-LD safe for embedding in <script> (escapes <, >, &)."""
    text = json.dumps(data, ensure_ascii=False)
    return mark_safe(text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))


def organization_schema():
    from apps.settings_manager.models import SiteSettings, SocialLink

    site = SiteSettings.load()
    data = {"@context": "https://schema.org", "@type": "Organization", "name": site.legal_name or site.site_name_fa,
            "alternateName": site.site_name_en, "url": settings.SITE_URL + "/"}
    if site.logo:
        data["logo"] = absolute(site.logo.url)
    same = [s.url for s in SocialLink.objects.filter(is_active=True)]
    if same:
        data["sameAs"] = same
    contact = {}
    if site.phone:
        contact["telephone"] = site.phone
    if site.email:
        contact["email"] = site.email
    if contact:
        data["contactPoint"] = {"@type": "ContactPoint", "contactType": "customer service", **contact}
    return data


def website_schema():
    from django.urls import reverse

    from apps.settings_manager.models import SiteSettings

    return {"@context": "https://schema.org", "@type": "WebSite", "name": SiteSettings.load().site_name_fa, "url": settings.SITE_URL + "/",
            "potentialAction": {"@type": "SearchAction", "target": settings.SITE_URL + reverse("core:search") + "?q={search_term_string}", "query-input": "required name=search_term_string"}}


def breadcrumb_schema(crumbs):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": name, "item": absolute(url)} for i, (name, url) in enumerate(crumbs)]}


def build_seo(request, obj=None, title="", description="", image=None, breadcrumbs=None, schemas=None, og_type="website", robots=None):
    from apps.seo.models import SEOSettings
    from apps.settings_manager.models import SiteSettings

    seo_settings, site = SEOSettings.load(), SiteSettings.load()
    get = lambda attr: getattr(obj, attr, "") if obj is not None else ""  # noqa: E731
    page_title = get("seo_title") or title or site.site_name_fa
    full_title = page_title if page_title == site.site_name_fa else page_title + seo_settings.default_title_suffix
    desc = get("meta_description") or strip_tags(description or "")[:165] or seo_settings.default_meta_description or site.tagline
    img = get("og_image") or image or seo_settings.default_og_image
    robots_value = robots or get("meta_robots") or "index,follow"
    if seo_settings.block_all_crawlers:
        robots_value = "noindex,nofollow"
    page_num = request.GET.get("page")
    canonical = get("canonical_url") or absolute(request.path + (f"?page={page_num}" if page_num and page_num != "1" else ""))
    crumbs = [("خانه", "/")] + list(breadcrumbs or [])
    ld = list(schemas or [])
    if len(crumbs) > 1:
        ld.append(breadcrumb_schema(crumbs))
    return {
        "title": full_title, "description": desc, "robots": robots_value.replace(",", ", "), "canonical": canonical,
        "og_title": get("og_title") or page_title, "og_description": get("og_description") or desc,
        "og_image": absolute(img.url) if img else "", "og_type": og_type,
        "twitter_card": get("twitter_card") or "summary_large_image", "twitter_site": seo_settings.twitter_site,
        "breadcrumbs": crumbs if len(crumbs) > 1 else [], "jsonld": [jsonld(x) for x in ld],
    }
