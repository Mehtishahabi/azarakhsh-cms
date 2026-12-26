"""Rebuild the homepage with the «هورشید سینمایی» (cinematic, light) sections using this site's own content.

Existing homepage sections are kept but deactivated, and a revision is captured first, so the previous
layout can be restored from the page builder. Only real company content already in the DB is reused
(products, articles, media, about text); nothing new about the company is invented.
"""
from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.blog.models import Article
from apps.cms.models import Page, PageRevision, PageSection
from apps.products.models import Product
from apps.settings_manager.models import ThemeSettings

PRODUCT_SLUGS = ["sunflower-oil", "soybean-oil", "canola-oil", "soy-sunflower-oil", "canola-sunflower-oil"]
ARTICLE_SLUGS = ["choosing-cooking-oil", "sunflower-soy-canola", "oil-storage"]


class Command(BaseCommand):
    help = "Build the cinematic (light) homepage from existing Horshid content and activate the cinematic theme."

    def add_arguments(self, parser):
        parser.add_argument("--no-activate", action="store_true", help="Only build sections; keep the current public theme.")

    @transaction.atomic
    def handle(self, *args, **opts):
        page = Page.objects.filter(kind=Page.Kind.HOME).first()
        if page is None:
            raise CommandError("Homepage not found.")
        old = list(page.sections.order_by("order", "id"))
        if any(s.section_type.startswith("cine_") and s.is_active for s in old):
            raise CommandError("Homepage already uses cinematic sections; nothing changed.")

        products = {p.slug: p for p in Product.objects.live().select_related("main_image").filter(slug__in=PRODUCT_SLUGS)}
        products = [products[s] for s in PRODUCT_SLUGS if s in products and products[s].main_image_id]
        articles = {a.slug: a for a in Article.objects.live().filter(slug__in=ARTICLE_SLUGS)}
        articles = [articles[s] for s in ARTICLE_SLUGS if s in articles and articles[s].featured_image_id]
        if not products:
            raise CommandError("No published products with images found.")

        # Reuse media already chosen for the current homepage (hero videos/posters, banners).
        by_type = {}
        for s in old:
            by_type.setdefault(s.section_type, []).append(s.data or {})
        kv = (by_type.get("key_visual") or [{}])[0]
        videos = [v for v in kv.get("videos") or [] if v.get("video")]
        hero_video = videos[0] if videos else {}
        banners = by_type.get("banner_single") or []
        about = (by_type.get("text_image_n3") or [{}])[0]
        carousel = ((by_type.get("banner_carousel") or [{}])[0].get("items")) or []
        img = lambda d, k="media": d.get(k) if isinstance(d.get(k), int) else None  # noqa: E731
        first = products[0].main_image_id

        about_img = img(about) or first
        guide = banners[0] if banners else {}
        contact = banners[1] if len(banners) > 1 else {}
        products_banner = img(carousel[1], "image") if len(carousel) > 1 else first

        specs = [
            ("cine_hero", "آغازین (ویدیو)", {
                "title": "هورشید تابان انرژی پایدار",
                "subtitle": "بسته‌بندی انواع روغن‌ها و چربی‌های گیاهی و حیوانی در نیشابور",
                "cta_text": "مشاهده محصولات", "cta_link": "/products/", "cta2_text": "درباره ما", "cta2_link": "/about/",
                "media": hero_video.get("video") or about_img, "poster": hero_video.get("poster"),
                "overlay": 35, "text_position": "center", "mobile_text_position": "bottom", "height": "100", "cta_style": "outline",
            }),
            ("cine_cards", "آشنایی (۳ کارت)", {
                "title": "خانه هورشید", "columns": "3", "ratio": "16/9",
                "items": [
                    {"media": about_img, "title": "آشنایی با ما", "subtitle": "هورشید در نیشابور", "link_text": "بیشتر بدانید", "link": "/about/"},
                    {"media": products_banner or first, "title": "محصولات", "subtitle": "روغن‌های گیاهی خوراکی", "link_text": "مشاهده محصولات", "link": "/products/"},
                    {"media": img(contact) or first, "title": "تماس با ما", "subtitle": "واحد بازرگانی و ارتباط با مشتریان", "link_text": "ارتباط با ما", "link": "/contact/"},
                ],
            }),
            ("cine_models", "ویترین محصولات", {
                "title": "محصولات هورشید",
                "items": [{"image": p.main_image_id, "title": p.name, "alt": p.name, "link_text": "مشاهده محصول", "link": p.get_absolute_url()} for p in products[:6]],
            }),
            ("cine_frame", "بنر راهنمای محصول", {
                "eyebrow": "راهنمای محصول", "title": guide.get("title") or "انتخاب آگاهانه روغن", "subtitle": guide.get("text") or "",
                "cta_text": guide.get("cta_text") or "", "cta_link": guide.get("cta_link") or "",
                "media": img(guide) or first, "mobile_media": img(guide, "mobile_media"), "overlay": 35,
                "text_position": "center", "inset": True, "height": "90", "cta_style": "solid",
            }),
            ("cine_split", "درباره ما", {
                "eyebrow": "درباره ما", "title": about.get("title") or "هورشید در نیشابور", "body": about.get("text") or "",
                "cta_text": about.get("cta_text") or "آشنایی با هورشید", "cta_link": about.get("cta_link") or "/about/",
                "media": about_img, "media_side": "end", "ratio": "4/5", "overlay": 0,
            }),
        ]
        if articles:
            specs.append(("cine_cards", "دانستنی‌ها (مقالات)", {
                "title": "دانستنی‌های روغن خوراکی", "columns": str(min(3, len(articles))) if len(articles) >= 2 else "2", "ratio": "16/10",
                "items": [{"media": a.featured_image_id, "title": a.title, "subtitle": "", "link_text": "مطالعه مقاله", "link": a.get_absolute_url()} for a in articles],
            }))
        specs.append(("cine_cta", "فراخوان تماس", {
            "eyebrow": "ارتباط با ما", "title": contact.get("title") or "همراه شما در انتخاب محصول", "subtitle": contact.get("text") or "",
            "cta_text": "تماس با ما", "cta_link": "/contact/", "cta2_text": "مشاهده محصولات", "cta2_link": "/products/",
            "media": img(contact), "mobile_media": img(contact, "mobile_media"), "overlay": 45,
        }))

        PageRevision.capture(page, None, note="پیش از نصب صفحه اصلی سینمایی")
        page.sections.filter(is_active=True).update(is_active=False)
        start = (max((s.order for s in old), default=0) + 1)
        for n, (key, name, data) in enumerate(specs):
            sec = PageSection(page=page, section_type=key, admin_name=name, data=data, order=start + n,
                              spacing="none", animation="none", background="default")
            sec.validate_data()
            sec.save()
        page.publish()

        if not opts["no_activate"]:
            theme = ThemeSettings.objects.get_or_create(pk=1)[0]
            theme.site_theme = "cinematic"
            theme.save()
        cache.clear()
        self.stdout.write(self.style.SUCCESS(f"Cinematic homepage installed: {len(specs)} sections (previous {len(old)} kept inactive)."))
