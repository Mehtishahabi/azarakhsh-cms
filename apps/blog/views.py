from django.core.paginator import Paginator
from django.db.models import F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from apps.core.seo import absolute, build_seo
from apps.settings_manager.models import SiteSettings

from .models import Article, ArticleCategory, ArticleTag


def _enabled():
    if not SiteSettings.load().enable_blog:
        raise Http404


def article_list(request, category=None, tag=None):
    _enabled()
    qs = Article.objects.live().select_related("featured_image", "category", "author")
    crumbs = [("مقالات و اخبار", "/blog/")]
    title = "مقالات و اخبار"
    if category:
        qs, title = qs.filter(category=category), category.name
        crumbs.append((category.name, request.path))
    if tag:
        qs, title = qs.filter(tags=tag), f"برچسب: {tag.name}"
        crumbs.append((tag.name, request.path))
    kind = request.GET.get("kind")
    if kind in dict(Article.Kind.choices):
        qs = qs.filter(kind=kind)
    q = request.GET.get("q", "").strip()[:100]
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(excerpt__icontains=q) | Q(body__icontains=q))
    page = Paginator(qs, 9).get_page(request.GET.get("page"))
    seo = build_seo(request, category, title=title, description=getattr(category, "description", ""), breadcrumbs=crumbs,
                    robots="noindex,follow" if (q or tag) else None)
    return render(request, "frontend/blog/list.html", {"page_obj": page, "categories": ArticleCategory.objects.filter(articles__status="published").distinct(), "category": category, "tag": tag, "q": q, "kind": kind, "seo": seo})


def category_detail(request, slug):
    return article_list(request, category=get_object_or_404(ArticleCategory, slug=slug))


def tag_detail(request, slug):
    return article_list(request, tag=get_object_or_404(ArticleTag, slug=slug))


def article_detail(request, slug):
    _enabled()
    article = get_object_or_404(Article.objects.live().select_related("featured_image", "category", "author"), slug=slug)
    Article.objects.filter(pk=article.pk).update(view_count=F("view_count") + 1)
    crumbs = [("مقالات و اخبار", "/blog/")]
    if article.category:
        crumbs.append((article.category.name, article.category.get_absolute_url()))
    crumbs.append((article.title, request.path))
    schema = {"@context": "https://schema.org", "@type": "NewsArticle" if article.kind == "news" else "Article",
              "headline": article.title[:110], "datePublished": article.display_date.isoformat(), "dateModified": article.updated_at.isoformat(),
              "mainEntityOfPage": absolute(article.get_absolute_url()),
              "author": {"@type": "Person", "name": article.author.display_name} if article.author else {"@type": "Organization", "name": SiteSettings.load().site_name_fa},
              "publisher": {"@type": "Organization", "name": SiteSettings.load().site_name_fa}}
    if article.featured_image:
        schema["image"] = absolute(article.featured_image.url)
    seo = build_seo(request, article, title=article.title, description=article.excerpt, image=article.featured_image, breadcrumbs=crumbs, schemas=[schema], og_type="article")
    related = list(article.related_articles.live()[:3]) or list(Article.objects.live().filter(category=article.category).exclude(pk=article.pk).select_related("featured_image")[:3])
    request.analytics_type = "article"
    return render(request, "frontend/blog/detail.html", {"article": article, "seo": seo, "related": related, "toc": article.table_of_contents() if article.show_toc else [],
                                                        "share_url": absolute(article.get_absolute_url())})
