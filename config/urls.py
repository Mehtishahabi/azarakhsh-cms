from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from apps.careers.views import download_resume
from apps.cms import views as cms_views
from apps.core import views as core_views

core_patterns = ([
    path("", cms_views.home, name="home"),
    path("search/", core_views.search, name="search"),
], "core")

urlpatterns = [
    path("", include(core_patterns)),
    path("robots.txt", core_views.robots_txt, name="robots"),
    path("health/", core_views.health, name="health"),
    path("", include("apps.seo.urls")),
    path("dashboard/", include("apps.dashboard.urls")),
    path("dashboard/applications/<int:pk>/resume/", download_resume, name="resume_download"),
    path("accounts/", include("apps.accounts.urls")),
    path(settings.DJANGO_ADMIN_URL, admin.site.urls),
    path("products/", include("apps.products.urls")),
    path("blog/", include("apps.blog.urls")),
    path("careers/", include("apps.careers.urls")),
    path("", include("apps.contacts.urls")),
    path("", include("apps.cms.urls")),
]

if settings.DEBUG or settings.SERVE_MEDIA:
    urlpatterns += [re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]

# Catch-all for CMS pages: must stay last.
urlpatterns += [re_path(r"^(?P<path>(?:[\w\-]+/)+)$", cms_views.page_detail, name="cms_page")]

handler404 = "apps.core.views.error_404"
handler403 = "apps.core.views.error_403"
handler500 = "apps.core.views.error_500"
