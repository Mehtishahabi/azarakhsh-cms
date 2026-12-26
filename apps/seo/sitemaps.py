from django.contrib.sitemaps import Sitemap


class _Base(Sitemap):
    protocol = "https"

    def get_domain(self, site=None):
        from urllib.parse import urlparse

        from django.conf import settings

        parsed = urlparse(settings.SITE_URL)
        self.protocol = parsed.scheme or "https"
        return parsed.netloc

    def lastmod(self, obj):
        return obj.updated_at

    def _filter(self, qs):
        return qs.filter(include_in_sitemap=True).exclude(meta_robots__startswith="noindex").filter(canonical_url="")


class PageSitemap(_Base):
    changefreq = "weekly"

    def items(self):
        from apps.cms.models import Page

        return self._filter(Page.objects.live()).order_by("path")

    def priority(self, obj):
        return 1.0 if obj.kind == "home" else 0.7


class ProductSitemap(_Base):
    changefreq, priority = "weekly", 0.8

    def items(self):
        from apps.products.models import Product

        return self._filter(Product.objects.live()).order_by("order")


class ProductCategorySitemap(_Base):
    changefreq, priority = "weekly", 0.6

    def items(self):
        from apps.products.models import ProductCategory

        return self._filter(ProductCategory.objects.filter(is_active=True))


class ArticleSitemap(_Base):
    changefreq, priority = "monthly", 0.6

    def items(self):
        from apps.blog.models import Article
        from apps.settings_manager.models import SiteSettings

        if not SiteSettings.load().enable_blog:
            return Article.objects.none()
        return self._filter(Article.objects.live()).order_by("-published_at")


class ProjectSitemap(_Base):
    changefreq, priority = "monthly", 0.5

    def items(self):
        from apps.cms.models import Project
        from apps.settings_manager.models import SiteSettings

        if not SiteSettings.load().enable_projects:
            return Project.objects.none()
        return self._filter(Project.objects.live())


class CareerSitemap(_Base):
    changefreq, priority = "weekly", 0.4

    def items(self):
        from apps.careers.models import CareerPosition
        from apps.settings_manager.models import SiteSettings

        if not SiteSettings.load().enable_careers:
            return CareerPosition.objects.none()
        return self._filter(CareerPosition.objects.live())


SITEMAPS = {"pages": PageSitemap, "products": ProductSitemap, "product-categories": ProductCategorySitemap, "articles": ArticleSitemap, "projects": ProjectSitemap, "careers": CareerSitemap}
