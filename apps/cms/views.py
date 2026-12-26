from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from apps.core.seo import build_seo, organization_schema, website_schema
from apps.settings_manager.models import SiteSettings

from .models import Page, Project
from .rendering import render_sections


def _faq_schema(request):
    items = getattr(request, "faq_schema_items", [])
    if not items:
        return []
    from django.utils.html import strip_tags

    return [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}} for q, a in items]}]


def render_page(request, page):
    sections_html = render_sections(page.public_sections(), request)
    crumbs = []
    if page.kind != Page.Kind.HOME and page.show_breadcrumb:
        node, chain = page.parent, []
        while node:
            if node.is_live:
                chain.insert(0, (node.title, node.path))
            node = node.parent
        crumbs = chain + [(page.title, page.path)]
    schemas = _faq_schema(request)
    if page.kind == Page.Kind.HOME:
        from apps.seo.models import SEOSettings

        schemas = [website_schema()] + ([organization_schema()] if SEOSettings.load().organization_schema_enabled else []) + schemas
    seo = build_seo(request, page, title=page.title, description=page.summary, breadcrumbs=crumbs, schemas=schemas)
    request.analytics_type = "page"
    return render(request, "frontend/page.html", {"page": page, "sections_html": sections_html, "seo": seo, "is_home": page.kind == Page.Kind.HOME})


def home(request):
    page = Page.objects.live().filter(kind=Page.Kind.HOME).first()
    if page is None:
        return render(request, "frontend/empty_home.html", {"seo": build_seo(request)})
    return render_page(request, page)


def page_detail(request, path):
    page = get_object_or_404(Page.objects.live(), path=f"/{path}")
    if page.kind == Page.Kind.HOME:
        raise Http404
    # A child page is only reachable when its whole parent chain is live.
    node = page.parent
    while node:
        if not node.is_live:
            raise Http404
        node = node.parent
    return render_page(request, page)


def project_list(request):
    if not SiteSettings.load().enable_projects:
        raise Http404
    page = Paginator(Project.objects.live().select_related("cover"), 12).get_page(request.GET.get("page"))
    return render(request, "frontend/projects/list.html", {"page_obj": page, "seo": build_seo(request, title="پروژه‌ها و فعالیت‌ها", breadcrumbs=[("پروژه‌ها", request.path)])})


def project_detail(request, slug):
    if not SiteSettings.load().enable_projects:
        raise Http404
    project = get_object_or_404(Project.objects.live().select_related("cover"), slug=slug)
    seo = build_seo(request, project, title=project.title, description=project.summary, image=project.cover,
                    breadcrumbs=[("پروژه‌ها", "/projects/"), (project.title, request.path)])
    return render(request, "frontend/projects/detail.html", {"project": project, "gallery": project.gallery.all(), "seo": seo})
