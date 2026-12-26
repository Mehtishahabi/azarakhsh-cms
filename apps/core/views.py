from django.conf import settings
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import cache_control

from .sanitizer import strip_tags_text
from .seo import build_seo

SEARCH_TYPES = [("pages", "صفحات"), ("products", "محصولات"), ("articles", "مقالات"), ("projects", "پروژه‌ها")]


def _search_qs(model, q, fields):
    qs = model.objects.live()
    if connection.vendor == "postgresql":
        from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector

        vector = SearchVector(*fields, config="simple")
        query = SearchQuery(q, config="simple", search_type="websearch")
        ranked = qs.annotate(rank=SearchRank(vector, query)).filter(rank__gt=0)
        fallback = Q()
        for f in fields:
            fallback |= Q(**{f"{f}__icontains": q})
        return (ranked | qs.filter(fallback).annotate(rank=SearchRank(vector, query))).distinct().order_by("-rank")
    cond = Q()
    for f in fields:
        cond |= Q(**{f"{f}__icontains": q})
    return qs.filter(cond)


def search(request):
    from apps.blog.models import Article
    from apps.cms.models import Page, Project
    from apps.products.models import Product
    from apps.settings_manager.models import SiteSettings

    site = SiteSettings.load()
    q = request.GET.get("q", "").strip()[:100]
    kind = request.GET.get("type", "")
    results = []
    if len(q) >= 2:
        sources = {
            "pages": (Page, ["title", "summary"], "title", "summary"),
            "products": (Product, ["name", "short_description", "description"], "name", "short_description"),
        }
        if site.enable_blog:
            sources["articles"] = (Article, ["title", "excerpt", "body"], "title", "excerpt")
        if site.enable_projects:
            sources["projects"] = (Project, ["title", "summary", "body"], "title", "summary")
        for key, (model, fields, title_f, summary_f) in sources.items():
            if kind and kind != key:
                continue
            for obj in _search_qs(model, q, fields)[:50]:
                summary = getattr(obj, summary_f) or strip_tags_text(getattr(obj, "body", "") or getattr(obj, "description", ""))
                results.append({"type": dict(SEARCH_TYPES)[key], "title": getattr(obj, title_f), "summary": summary[:220], "url": obj.get_absolute_url()})
    page = Paginator(results, 10).get_page(request.GET.get("page"))
    seo = build_seo(request, title=f"جست‌وجو: {q}" if q else "جست‌وجو", robots="noindex,follow", breadcrumbs=[("جست‌وجو", request.path)])
    types = [t for t in SEARCH_TYPES if t[0] in ("pages", "products") or (t[0] == "articles" and site.enable_blog) or (t[0] == "projects" and site.enable_projects)]
    return render(request, "frontend/search/results.html", {"q": q, "page_obj": page, "type": kind, "types": types, "total": len(results), "seo": seo})


@cache_control(max_age=3600)
def robots_txt(request):
    from apps.seo.models import SEOSettings

    s = SEOSettings.load()
    lines = ["User-agent: *"]
    if s.block_all_crawlers:
        lines.append("Disallow: /")
    else:
        lines += ["Disallow: /dashboard/", "Disallow: /accounts/", "Disallow: /admin/", "Disallow: /search/", "Allow: /"]
        extra = [ln.strip() for ln in s.robots_extra.splitlines() if ln.strip().lower().startswith(s.ROBOTS_ALLOWED)]
        if extra:
            lines += [""] + extra
    lines += ["", f"Sitemap: {settings.SITE_URL}{reverse('seo:sitemap')}"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


def health(request):
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        return JsonResponse({"status": "ok"})
    except Exception:
        return JsonResponse({"status": "error"}, status=503)


def error_404(request, exception=None):
    return render(request, "frontend/errors/404.html", {"seo": None}, status=404)


def error_403(request, exception=None):
    template = "dashboard/errors/403.html" if request.path.startswith("/dashboard/") else "frontend/errors/403.html"
    return render(request, template, {"seo": None}, status=403)


def error_500(request):
    # Minimal context: DB may be the reason we're here.
    from django.template import loader

    return HttpResponse(loader.get_template("frontend/errors/500.html").render({}), status=500)


def csrf_failure(request, reason=""):
    return render(request, "frontend/errors/403.html", {"seo": None, "csrf": True}, status=403)
