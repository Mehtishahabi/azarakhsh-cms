from django import template
from django.urls import reverse

from apps.accounts.permissions import can

register = template.Library()

# (group title, icon, [(label, url name, url kwargs, module, action)])
NAV = [
    ("داشبورد", "home", [
        ("نمای کلی", "dashboard:index", {}, None, None),
        ("آمار و گزارش‌ها", "dashboard:reports", {}, "pages", "view"),
        ("فعالیت‌های اخیر", "dashboard:activity", {}, "audit", "view"),
    ]),
    ("مدیریت محتوا", "layers", [
        ("صفحات", "dashboard:pages_list", {}, "pages", "view"),
        ("صفحه اصلی", "__home_builder__", {}, "pages", "view"),
        ("سربرگ صفحات فهرست (محصولات، مقالات…)", "dashboard:listing_heroes_list", {}, "pages", "view"),
        ("اسلایدرها و بنرها", "dashboard:sliders_list", {}, "sliders", "view"),
        ("پروژه‌ها", "dashboard:projects_list", {}, "projects", "view"),
    ]),
    ("محصولات", "box", [
        ("فهرست محصولات", "dashboard:products_list", {}, "products", "view"),
        ("افزودن محصول", "dashboard:products_create", {}, "products", "create"),
        ("دسته‌بندی محصولات", "dashboard:product_categories_list", {}, "product_categories", "view"),
    ]),
    ("مقالات و اخبار", "file", [
        ("تمام مقالات", "dashboard:articles_list", {}, "articles", "view"),
        ("افزودن مقاله", "dashboard:articles_create", {}, "articles", "create"),
        ("دسته‌بندی‌ها", "dashboard:article_categories_list", {}, "article_categories", "view"),
        ("برچسب‌ها", "dashboard:article_tags_list", {}, "article_tags", "view"),
    ]),
    ("رسانه‌ها", "image", [
        ("کتابخانه تصاویر", "dashboard:media_library", {"kind": "image"}, "media", "view"),
        ("کتابخانه ویدیوها", "dashboard:media_library", {"kind": "video"}, "media", "view"),
        ("همه فایل‌ها", "dashboard:media_library", {}, "media", "view"),
        ("دسته‌بندی رسانه‌ها", "dashboard:media_folders_list", {}, "media_folders", "view"),
    ]),
    ("فرم‌ها و ارتباطات", "inbox", [
        ("پیام‌های تماس", "dashboard:contacts_list", {}, "contacts", "view"),
        ("درخواست‌های همکاری", "dashboard:cooperation_list", {}, "cooperation", "view"),
        ("فرصت‌های شغلی", "dashboard:careers_list", {}, "careers", "view"),
        ("درخواست‌های استخدام", "dashboard:applications_list", {}, "applications", "view"),
        ("تنظیمات فرم‌ها", "dashboard:form_settings", {}, "forms", None),
    ]),
    ("مدیریت سئو", "seo", [
        ("تنظیمات سئو، Robots و Sitemap", "dashboard:seo_settings", {}, "seo_settings", None),
        ("سئوی صفحات", "dashboard:pages_list", {}, "pages", "edit"),
        ("Redirectها", "dashboard:redirects_list", {}, "redirects", "view"),
    ]),
    ("ظاهر سایت", "palette", [
        ("رنگ‌ها و تایپوگرافی", "dashboard:theme", {}, "theme", None),
        ("فونت‌ها", "dashboard:fonts", {}, "fonts", "view"),
        ("هدر و فوتر، لوگو", "dashboard:site_settings", {"section": "header-footer"}, "header_footer", None),
        ("منوها", "dashboard:menus_list", {}, "menus", "view"),
        ("شبکه‌های اجتماعی", "dashboard:social_list", {}, "social", "view"),
    ]),
    ("کاربران و دسترسی‌ها", "users", [
        ("کاربران", "dashboard:users_list", {}, "users", "view"),
        ("نقش‌ها و مجوزها", "dashboard:roles", {}, "roles", None),
        ("گزارش فعالیت‌ها", "dashboard:activity", {}, "audit", "view"),
    ]),
    ("تنظیمات", "settings", [
        ("تنظیمات عمومی", "dashboard:site_settings", {"section": "general"}, "general_settings", None),
        ("اطلاعات شرکت", "dashboard:site_settings", {"section": "company"}, "general_settings", None),
        ("اطلاعات تماس", "dashboard:site_settings", {"section": "contact"}, "general_settings", None),
        ("امنیت و محیط", "dashboard:security_overview", {}, "security_settings", None),
    ]),
]


def _url(name, kwargs):
    if name == "__home_builder__":
        from apps.cms.models import Page

        home = Page.objects.filter(kind="home").only("pk").first()
        return reverse("dashboard:page_builder", args=[home.pk]) if home else reverse("dashboard:pages_list")
    if name == "dashboard:media_library" and kwargs:
        return reverse(name) + "?kind=" + kwargs["kind"]
    return reverse(name, kwargs=kwargs or None)


@register.simple_tag(takes_context=True)
def dashboard_nav(context):
    request = context["request"]
    user = request.user
    groups = []
    for title, icon_name, items in NAV:
        links = []
        for label, name, kwargs, module, action in items:
            if module and not can(user, module, action or "view"):
                continue
            url = _url(name, kwargs)
            links.append({"label": label, "url": url, "active": False, "score": _match_score(request, url)})
        if links:
            groups.append({"title": title, "icon": icon_name, "links": links, "open": False})
    # Only the single best match is active (several links can share a prefix or even the same URL).
    best = max((link for g in groups for link in g["links"]), key=lambda link: link["score"], default=None)
    if best and best["score"] > 0:
        best["active"] = True
        for g in groups:
            g["open"] = best in g["links"]
    return groups


def _match_score(request, url):
    path, _, query = url.partition("?")
    if request.get_full_path() == url:
        return 100000  # exact incl. query string (e.g. media library ?kind=image)
    if request.path == path:
        return 50000 - (100 if query else 0)
    if path != "/dashboard/" and len(path) > 12 and request.path.startswith(path):
        return len(path)
    return 0


@register.filter
def can_do(user, spec):
    module, _, action = spec.partition(":")
    return can(user, module, action or "view")


@register.inclusion_tag("dashboard/components/status.html")
def status_badge(status):
    from apps.core.models import Status

    return {"status": status, "label": dict(Status.choices).get(status, status)}
