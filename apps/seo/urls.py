from django.contrib.sitemaps import views as sitemap_views
from django.urls import path
from django.views.decorators.cache import cache_page

from .sitemaps import SITEMAPS

app_name = "seo"
urlpatterns = [
    path("sitemap.xml", cache_page(900)(sitemap_views.index), {"sitemaps": SITEMAPS, "sitemap_url_name": "seo:sitemap_section"}, name="sitemap"),
    path("sitemap-<section>.xml", cache_page(900)(sitemap_views.sitemap), {"sitemaps": SITEMAPS}, name="sitemap_section"),
]
