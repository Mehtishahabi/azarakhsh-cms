from django.test import TestCase

from apps.cms.models import ListingHero
from apps.products.models import Product, ProductCategory
from apps.settings_manager.models import ThemeSettings

from .helpers import init_site


class PageHeroTests(TestCase):
    def setUp(self):
        init_site()
        self.cat = ProductCategory.objects.create(name="روغن", slug="oil")

    def test_classic_by_default(self):
        html = self.client.get("/products/").content.decode()
        self.assertIn('class="page-hero"', html)
        self.assertNotIn("page-hero-visual", html)

    def test_listing_setting_applies_and_object_overrides(self):
        ListingHero.objects.create(key="products", hero_style="visual", title="محصولات ما")
        self.assertIn("page-hero-visual", self.client.get("/products/").content.decode())
        self.assertIn("محصولات ما", self.client.get("/products/").content.decode())
        self.assertIn("page-hero-visual", self.client.get(self.cat.get_absolute_url()).content.decode())
        self.cat.hero_style = "classic"
        self.cat.save()
        html = self.client.get(self.cat.get_absolute_url()).content.decode()
        self.assertIn('class="page-hero"', html)
        self.cat.hero_style = "none"
        self.cat.save()
        html = self.client.get(self.cat.get_absolute_url()).content.decode()
        self.assertNotIn('class="page-hero', html)


class ProductCardStyleTests(TestCase):
    def setUp(self):
        init_site()
        p = Product(name="محصول آزمایشی", slug="test-product")
        p.mark_published()
        p.save()

    def test_theme_controls_card_style(self):
        theme = ThemeSettings.load()
        for style, marker in (("modern", "pc-modern"), ("minimal", "pc-minimal")):
            theme.product_card_style = style
            theme.save()
            html = self.client.get("/products/").content.decode()
            self.assertIn("محصول آزمایشی", html)
            self.assertIn(marker, html)
