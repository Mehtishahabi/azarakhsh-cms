"""Loads the reference homepage (nutella.com/us/en) as DEMO content: real texts, images and videos.

* Everything is created through the normal CMS models (media library, slider-free sections, products,
  articles, menus, theme), so every element stays editable/replaceable from the dashboard.
* Third-party trademarks and copyrighted media → development/demo only. The command refuses to run
  when DEBUG is False unless --allow-production is passed, and every created object is registered in
  DemoObject so `--remove` deletes it and restores the neutral Horsheed homepage.
"""
import os
import subprocess
import tempfile

from django.conf import settings
from django.core.cache import cache
from django.core.files import File
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.blog.models import Article, ArticleCategory
from apps.cms.models import Page, PageRevision, PageSection
from apps.core.models import DemoObject, Status
from apps.media_library.models import MediaAsset, MediaFolder
from apps.navigation.models import Menu, MenuItem
from apps.products.models import Product, ProductCategory
from apps.settings_manager.models import SiteSettings, SocialLink, ThemeSettings

BASE = "https://www.nutella.com"
VOD = "https://vod.ferrero.com/bdi/c997db37bd32446a/us/"
FILES = "/us/sites/nutella_us/files/"
THEME = "/us/brands/nutella/themes/custom/nutella_theme/"

ASSETS = {
    # key: (url, filename, title, alt)
    "logo": (BASE + THEME + "logo.png", "logo.png", "Logo", "Nutella"),
    "logo_white": (BASE + THEME + "logo-white.png", "logo-white.png", "Logo white", "Nutella"),
    "v_classic": (VOD + "spread_classic_hand_open_16x9.mp4", "classic.mp4", "Nutella® Classic", ""),
    "v_peanut": (VOD + "spread_peanut_16x9_logo.mp4", "peanut.mp4", "Nutella® Peanut", ""),
    "v_icecream": (VOD + "ice_cream_pot_16x9-v2.mp4", "ice-cream.mp4", "Nutella Ice Cream", ""),
    "v_cone": (VOD + "ice_cream_cone_16x9-v2.mp4", "ice-cream-cone.mp4", "Nutella Ice Cream Cone", ""),
    "v_breadsticks": (VOD + "nut-go_breadstick_openpack_16x9.mp4", "breadsticks.mp4", "Nutella &GO! Breadsticks", ""),
    "v_pretzel": (VOD + "nut-go_pretzel_openpack_16x9.mp4", "pretzel.mp4", "Nutella & GO! Pretzel", ""),
    "v_biscuits": (VOD + "biscuits_product_experience_10sec_16x9.mp4", "biscuits.mp4", "Nutella Biscuits", ""),
    "v_bready": (VOD + "bready_product_experience_10sec_16x9.mp4", "bready.mp4", "Nutella B-Ready", ""),
    "v_actions": ("https://vod.ferrero.com/bdi/4a0ac8231449c795/us/our_action_16x9.mp4", "our-actions.mp4", "Video Our Actions 16:9", ""),
    "v_actions_m": ("https://vod.ferrero.com/bdi/4a0ac8231449c795/us/our_action_mobile.mp4", "our-actions-mobile.mp4", "Video Our Actions Mobile", ""),
    "audio": (BASE + FILES + "2026-02/nutella-dna-track-loop_cut.mp3", "dna-track.mp3", "Nutella DNA track", ""),
    "peanut_d": (BASE + FILES + "styles/scale_width_2880/public/2026-04/banner_desk-peanut.jpg", "banner-peanut.jpg", "Banner desk peanut", "Nutella® Peanut"),
    "peanut_m": (BASE + FILES + "styles/scale_width_1440/public/2026-04/banner_mob-peanut.png", "banner-peanut-mobile.png", "Banner mob peanut", "Nutella® Peanut"),
    "cafe_d": (BASE + FILES + "styles/scale_width_2880/public/2026-02/nutella-cafe-a-new-place-counter-background.jpg", "cafe.jpg", "New Place Cafe Counter", "New Place Cafe Counter"),
    "cafe_m": (BASE + FILES + "styles/scale_width_1440/public/2026-02/nutella-cafe-a-new-place-counter-mobile.jpg", "cafe-mobile.jpg", "New Place Cafe Counter mobile", "New Place Cafe Counter"),
    "all_products": (BASE + FILES + "2026-02/all_products_4x5.jpg", "all-products.jpg", "All products", "All products"),
    "packshot": (BASE + FILES + "2026-02/nutella_packshot_jar371-1.png", "packshot.png", "Jar packshot", "Nutella jar"),
    "r_brownies": (BASE + FILES + "styles/scale_width_768/public/2025-07/nutella-r-brownies-recipe.jpg", "brownies.jpg", "Brownies", "The Nutella® brownie is placed on a cooling rack lined with parchment paper."),
    "r_mug": (BASE + FILES + "styles/scale_width_768/public/2025-07/mug-cake-au-nutella.jpg", "mug-cake.jpg", "Mug cake", "Four mug cakes are displayed on a red place mat."),
    "r_cheesecake": (BASE + FILES + "styles/scale_width_768/public/2025-07/no-bake-cheesecake-nutella-reshoots.jpg", "cheesecake.jpg", "No bake cheesecake", "A no bake cheesecake with swirls of Nutella® on top."),
    "r_puffs": (BASE + FILES + "styles/scale_width_768/public/2025-07/choux_pastries_visual.jpg", "cream-puffs.jpg", "Cream puffs", "Eight cream puffs filled with cream and Nutella®."),
    "i_cocoa": (BASE + THEME + "components/sections/hp-ingredient/images/cocoa.png", "cocoa.png", "Cocoa", "Cocoa"),
    "i_palm": (BASE + THEME + "components/sections/hp-ingredient/images/palm.png", "palm.png", "Palm Oil", "Palm Oil"),
    "i_nuts": (BASE + THEME + "components/sections/hp-ingredient/images/nuts.png", "nuts.png", "Hazelnuts", "Hazelnuts"),
    "i_milk": (BASE + THEME + "components/sections/hp-ingredient/images/milk.png", "milk.png", "Milk", "Milk"),
    "i_leaf1": (BASE + THEME + "components/sections/hp-ingredient/images/leaf1.png", "leaf1.png", "Leaf 1", ""),
    "i_leaf2": (BASE + THEME + "components/sections/hp-ingredient/images/leaf2.png", "leaf2.png", "Leaf 2", ""),
    "heritage": (BASE + FILES + "styles/scale_width_1440/public/2026-02/vintage-pasticceria-shopfront-people.png", "heritage.png", "Vintage pasticceria shopfront", 'Vintage black and white photo of a "Pasticceria" shopfront'),
    "store": (BASE + FILES + "styles/scale_width_2880/public/2026-02/nutella-store-jar-lid.jpg", "store.jpg", "Store jar lid", "Hands hold a large white container lid."),
    "s_world": (BASE + FILES + "2026-05/11_card_story_normal-size.jpg", "story-out-of-this-world.jpg", "Story: Out of this world", "Out of this world"),
    "s_without": (BASE + FILES + "2026-02/01_card_story_normal-size.jpg", "story-what-world.jpg", "Story: What world would it be", "What world would it be without Nutella?"),
    "s_bread": (BASE + FILES + "2026-02/02_card_story_normal-size.jpg", "story-bread.jpg", "Story: Nutella&Bread", "Nutella&Bread"),
    "s_iconic": (BASE + FILES + "styles/scale_height_1150/public/2026-02/cover_nutella.png", "story-iconic.png", "Story: Iconic at the center", "Logo with background"),
}

RECIPES = [
    ("r_brownies", "Nutella® Brownies Recipe", "nutella-brownies", "45 min", "Easy"),
    ("r_mug", "Nutella® Mug Cake Recipe", "nutella-mug-cake", "17 min", "Easy"),
    ("r_cheesecake", "Nutella® No Bake Cheesecake Recipe", "nutella-no-bake-cheesecake", "5 h 40 min", "Easy"),
    ("r_puffs", "Nutella® Cream Puffs Recipe", "nutella-cream-puffs", "2 h", "Hard"),
]
STORIES = [
    ("s_world", "Out of this world", "out-of-this-world",
     "April 6, 2026: a memorable date for all of us! During NASA’s Artemis II mission, a jar of Nutella was spotted floating inside the Orion spaceship. No script. No paid placement."),
    ("s_without", "What world would it be without Nutella?", "what-world-would-it-be-without-nutella",
     "The iconic tagline “What world would it be without Nutella?” first appeared in Italy in 1994, into the unforgettable Party spot—turned a simple baguette topped with lit candles into the most surprising birthday moment."),
    ("s_bread", "Nutella&Bread", "nutella-and-bread", "The magic of “Bread and Nutella®” is promoted worldwide, with 43 countries embracing this simple yet iconic pairing."),
    ("s_iconic", "Iconic at the center, growing all around", "iconic-at-the-center-growing-all-around",
     "Nutella® keeps spreading taste, positivity and togetherness in new ways, expanding into delicious categories that range from snacks and biscuits to ice cream and frozen bakery—always with the same irresistible spirit."),
]
CATEGORIES = [
    ("Spread", "spread", "v_classic", [("Nutella® Classic", "nutella-classic", "v_classic"), ("Nutella® Peanut", "nutella-peanut", "v_peanut")]),
    ("Ice Cream", "ice-cream", "v_cone", [("Ice Cream Cones", "ice-cream-cones", "v_cone"), ("Ice Cream", "nutella-ice-cream", "v_icecream")]),
    ("Snacks", "snacks", "v_pretzel", [("Nutella & GO! Pretzel", "nutella-and-go-pretzel", "v_pretzel"), ("Nutella &GO! Breadsticks", "nutella-and-go-breadsticks", "v_breadsticks")]),
    ("Biscuits", "biscuits", "v_biscuits", [("Nutella Biscuits", "nutella-biscuits", "v_biscuits"), ("Nutella B-Ready", "nutella-b-ready", "v_bready")]),
]
PEANUT_TEXT = "A new taste experience that blends the unmistakable creaminess of Nutella® with the delicious taste of roasted peanuts."


def curl(url, dest):
    # curl is used because some environments block Python's TLS stack to these CDNs.
    r = subprocess.run(["curl", "-sSfL", "-m", "180", "-A", "Mozilla/5.0", "-o", dest, url], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(dest) or os.path.getsize(dest) == 0:
        raise CommandError(f"Download failed: {url} ({r.stderr.strip()})")


class Command(BaseCommand):
    help = "Load (or --remove) the reference homepage demo content. Development/demo only."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true", help="Delete all demo content and restore the neutral homepage.")
        parser.add_argument("--allow-production", action="store_true", help="Run even when DEBUG=False (not recommended: third-party trademarks).")

    def handle(self, *args, remove=False, allow_production=False, **options):
        if remove:
            return self.remove()
        if not settings.DEBUG and not allow_production:
            raise CommandError("Reference demo contains third-party trademarks/media and is for development only. Use --allow-production to override.")
        self.stdout.write("Downloading reference media (this can take a minute)")
        media = self.download()
        with transaction.atomic():
            self.build(media)
        cache.clear()
        self.stdout.write(self.style.SUCCESS("Reference demo loaded. Every element is editable in the dashboard. Remove with --remove."))

    # ------------------------------------------------------------------ media
    def download(self):
        from apps.dashboard.views.media import store_upload

        folder, _ = MediaFolder.objects.get_or_create(name="Reference demo (nutella.com) — remove before launch", parent=None)
        DemoObject.track(folder)
        out = {}
        with tempfile.TemporaryDirectory(prefix="refdemo-") as tmp:
            for key, (url, filename, title, alt) in ASSETS.items():
                path = os.path.join(tmp, filename)
                curl(url, path)
                with open(path, "rb") as fh:
                    django_file = File(fh, name=filename)
                    django_file.size = os.path.getsize(path)
                    asset, _dup = store_upload(django_file, None, folder, title=f"[DEMO] {title}")
                if alt and not asset.alt_text:
                    asset.alt_text = alt
                    asset.save(update_fields=["alt_text"])
                out[key] = DemoObject.track(asset)
                self.stdout.write(f"  ok  {title}")
        return out

    # ------------------------------------------------------------------ content
    def build(self, m):
        now = timezone.now()
        # Theme + identity
        theme = ThemeSettings.objects.get_or_create(pk=1)[0]
        theme.apply_preset("reference")
        theme.save()
        site = SiteSettings.objects.get_or_create(pk=1)[0]
        site.logo, site.logo_light, site.footer_logo = m["logo"], m["logo_white"], m["logo"]
        site.sticky_header = True
        site.header_cta_text, site.header_cta_url = "Shop", "/products/"
        site.copyright_text = "@Ferrero 2026 All rights reserved."
        site.footer_about = "If you like it, share it on"
        site.save()
        for i, (name, icon, url) in enumerate([("X", "x", "https://x.com/"), ("Facebook", "facebook", "https://facebook.com/"), ("Email", "mail", "mailto:info@example.com")]):
            if icon == "mail":
                continue
            DemoObject.track(SocialLink.objects.get_or_create(name=f"{name} (demo)", defaults={"icon": icon, "url": url, "order": 90 + i})[0])

        # Products & categories
        cats = {}
        for order, (name, slug, video_key, products) in enumerate(CATEGORIES):
            cat, _ = ProductCategory.objects.update_or_create(slug=slug, defaults={"name": name, "video": m[video_key], "order": order, "is_active": True})
            cats[slug] = DemoObject.track(cat)
            for p_order, (pname, pslug, pvideo) in enumerate(products):
                product, _ = Product.objects.update_or_create(slug=pslug, defaults={
                    "name": pname, "category": cat, "video": m[pvideo], "order": order * 10 + p_order, "status": Status.PUBLISHED,
                    "published_at": now, "is_featured": True, "main_image": m["packshot"] if pslug == "nutella-classic" else None,
                    "short_description": PEANUT_TEXT if pslug == "nutella-peanut" else ""})
                DemoObject.track(product)

        # Articles: recipes & stories
        recipes_cat = DemoObject.track(ArticleCategory.objects.update_or_create(slug="recipes", defaults={"name": "Recipes"})[0])
        stories_cat = DemoObject.track(ArticleCategory.objects.update_or_create(slug="stories", defaults={"name": "Stories"})[0])
        for i, (key, title, slug, *_rest) in enumerate(RECIPES):
            DemoObject.track(Article.objects.update_or_create(slug=slug, defaults={"title": title, "category": recipes_cat, "featured_image": m[key],
                                                                                  "status": Status.PUBLISHED, "published_at": now, "kind": "article", "order": -i})[0])
        for i, (key, title, slug, text) in enumerate(STORIES):
            DemoObject.track(Article.objects.update_or_create(slug=slug, defaults={"title": title, "excerpt": text, "body": f"<p>{text}</p>", "category": stories_cat,
                                                                                  "featured_image": m[key], "status": Status.PUBLISHED, "published_at": now, "kind": "news", "order": -i})[0])

        # Menus (header / footer / legal) — replaced; init_site restores defaults on --remove
        header = Menu.objects.get_or_create(location=Menu.Location.HEADER, defaults={"name": "منوی اصلی"})[0]
        header.items.all().delete()
        products_item = MenuItem.objects.create(menu=header, title="Products", link_type="route", route="products:list", order=0)
        for i, (name, slug, _v, products) in enumerate(CATEGORIES):
            parent = MenuItem.objects.create(menu=header, parent=products_item, title=name, link_type="product_category", product_category=cats[slug], order=i)
            for j, (pname, pslug, _pv) in enumerate(products):
                MenuItem.objects.create(menu=header, parent=parent, title=pname, link_type="url", url=f"/products/{pslug}/", order=j)
        MenuItem.objects.create(menu=header, title="Initiatives", link_type="url", url="/products/nutella-peanut/", order=1)
        MenuItem.objects.create(menu=header, title="Recipes", link_type="url", url="/blog/category/recipes/", order=2)
        MenuItem.objects.create(menu=header, title="Stories", link_type="url", url="/blog/category/stories/", order=3)
        MenuItem.objects.create(menu=header, title="Inside Nutella®", link_type="route", route="blog:list", order=4)
        footer = Menu.objects.get_or_create(location=Menu.Location.FOOTER, defaults={"name": "منوی فوتر"})[0]
        footer.items.all().delete()
        for i, (title, url) in enumerate([("Contact us", "/contact/"), ("Products", "/products/"), ("Initiatives", "/products/nutella-peanut/"),
                                          ("Recipes", "/blog/category/recipes/"), ("Stories", "/blog/category/stories/"), ("Inside Nutella®", "/blog/")]):
            MenuItem.objects.create(menu=footer, title=title, link_type="url", url=url, order=i)
        legal = Menu.objects.get_or_create(location=Menu.Location.LEGAL, defaults={"name": "لینک‌های حقوقی"})[0]
        legal.items.all().delete()
        for i, (title, url) in enumerate([("Cookie Policy", "/privacy/"), ("Privacy policy", "/privacy/"), ("Terms & Conditions", "/terms/"), ("Sitemap", "/sitemap.xml")]):
            MenuItem.objects.create(menu=legal, title=title, link_type="url", url=url, order=i)

        # Homepage — exact section order of the reference
        home = Page.objects.get(kind=Page.Kind.HOME)
        PageRevision.capture(home, None, note="قبل از بارگذاری دموی مرجع")
        home.sections.all().delete()
        cat_url = lambda slug: f"/products/category/{slug}/"  # noqa: E731
        sections = [
            ("key_visual", "Key visual (reference)", {
                "title": "Nutella® enjoy every bit",
                "links": [{"label": n, "link": cat_url(s)} for n, s in [("Spread", "spread"), ("Ice Cream", "ice-cream"), ("Biscuits", "biscuits"), ("Snacks", "snacks")]],
                "videos": [{"video": m[k].pk, "mobile_video": None, "poster": None, "title": m[k].title.replace("[DEMO] ", "")}
                           for k in ("v_classic", "v_peanut", "v_icecream", "v_cone", "v_breadsticks", "v_pretzel", "v_biscuits", "v_bready")],
                "audio": m["audio"].pk, "show_controls": True}),
            ("banner_carousel", "Initiatives", {"section_title": "INITIATIVES", "reverse": False, "items": [
                {"title": "Nutella® Peanut", "text": PEANUT_TEXT, "cta_text": "Discover more", "cta_link": "/products/nutella-peanut/", "image": m["peanut_d"].pk, "mobile_image": m["peanut_m"].pk},
                {"title": "Nutella® Cafe", "text": "Visit the Nutella® Cafe in Chicago, IL and enjoy a one-of-a-kind Nutella® experience.", "cta_text": "Discover more",
                 "cta_link": "/blog/category/stories/", "image": m["cafe_d"].pk, "mobile_image": m["cafe_m"].pk}]}),
            ("bento_grid", "Products", {"section_title": "PRODUCTS", "layout": "5a", "items": [
                {"label": "Spread", "link": cat_url("spread"), "image": None, "video": m["v_classic"].pk, "video2": m["v_peanut"].pk},
                {"label": "Ice Cream", "link": cat_url("ice-cream"), "image": None, "video": m["v_cone"].pk, "video2": m["v_icecream"].pk},
                {"label": "Biscuits", "link": cat_url("biscuits"), "image": None, "video": m["v_biscuits"].pk, "video2": m["v_bready"].pk},
                {"label": "Snacks", "link": cat_url("snacks"), "image": None, "video": m["v_breadsticks"].pk, "video2": m["v_pretzel"].pk},
                {"label": "Discover all products", "link": "/products/", "image": m["all_products"].pk, "video": None, "video2": None}]}),
            ("recipe_carousel", "Recipes", {"section_title": "Recipes", "columns": "3", "hover_text": "View", "cta_text": "Discover all recipes ", "cta_link": "/blog/category/recipes/",
                                            "items": [{"image": m[k].pk, "title": t, "link": f"/blog/{s}/", "tag1_icon": "clock", "tag1": time, "tag2_icon": "difficulty", "tag2": level}
                                                      for k, t, s, time, level in RECIPES]}),
            ("banner_single", "Our actions", {"section_title": "OUR ACTIONS", "align": "end", "media": m["v_actions"].pk, "mobile_media": m["v_actions_m"].pk, "poster": None,
                                              "title": "Our Actions", "text": "Discover Nutella's commitment to quality ingredients, our social responsibility, and sustainable packaging. Explore all of our actions for a better future.",
                                              "cta_text": "Discover more ", "cta_link": "/blog/"}),
            ("ingredients", "Inside – Ingredients", {"section_title": "INSIDE NUTELLA®", "title": "Ingredients",
                                                     "text": "7 quality ingredients, that's all.\nNutella® unmistakable recipe is the same worldwide. It is made by combining 7 carefully selected quality ingredients, ensuring its smooth creaminess and intense flavour.",
                                                     "cta_text": "Discover more ", "cta_link": "/blog/",
                                                     "items": [{"image": m["i_nuts"].pk, "label": "Hazelnuts"}, {"image": m["i_cocoa"].pk, "label": "Cocoa"},
                                                               {"image": m["i_palm"].pk, "label": "Palm Oil"}, {"image": m["i_milk"].pk, "label": "Milk"}],
                                                     "decor1": m["i_leaf1"].pk, "decor2": m["i_leaf2"].pk}),
            ("text_image_n3", "Inside – Heritage", {"section_title": "INSIDE NUTELLA®", "position": "start", "media": m["heritage"].pk, "title": "Our Heritage",
                                                   "text": "Do you know the history of Nutella®‘s signature recipe and unmistakable taste?", "cta_text": "Discover more ", "cta_link": "/blog/category/stories/"}),
            ("banner_single", "Store", {"section_title": "NUTELLA STORE", "align": "start", "media": m["store"].pk, "mobile_media": None, "poster": None, "title": "Discover the Nutella range",
                                        "text": "Explore our shop page and find delicious Nutella products featuring the iconic chocolate and hazelnut spread you know and love. Which one is your favourite?",
                                        "cta_text": "Discover more", "cta_link": "/products/"}),
            ("story_carousel", "Stories", {"section_title": "Stories", "cta_text": "Discover all stories", "cta_link": "/blog/category/stories/",
                                           "items": [{"image": m[k].pk, "title": t, "text": txt, "link": f"/blog/{s}/", "cta_text": "Read more"} for k, t, s, txt in STORIES]}),
        ]
        from apps.cms.sections import REGISTRY

        for i, (stype, name, data) in enumerate(sections):
            clean = REGISTRY[stype].clean(data)  # same validation as the dashboard
            PageSection.objects.create(page=home, section_type=stype, admin_name=f"[DEMO] {name}", data=clean, order=i + 1, animation="none", spacing="none")
        home.publish()

    # ------------------------------------------------------------------ remove
    @transaction.atomic
    def remove(self):
        count = 0
        for rec in DemoObject.objects.select_related("content_type").order_by("-id"):
            model = rec.content_type.model_class()
            obj = model._default_manager.filter(pk=rec.object_id).first()
            if obj is not None:
                if isinstance(obj, MediaAsset):
                    obj.delete_files()
                obj.delete()
                count += 1
        DemoObject.objects.all().delete()
        home = Page.objects.filter(kind=Page.Kind.HOME).first()
        if home:
            home.sections.all().delete()
        Menu.objects.filter(location__in=[Menu.Location.HEADER, Menu.Location.FOOTER, Menu.Location.LEGAL]).delete()
        site = SiteSettings.objects.get(pk=1)
        site.logo = site.logo_light = site.footer_logo = None
        site.header_cta_text = site.header_cta_url = site.footer_about = ""
        site.copyright_text = SiteSettings._meta.get_field("copyright_text").default
        site.save()
        theme = ThemeSettings.objects.get(pk=1)
        theme.apply_preset("horsheed")
        theme.save()
        call_command("init_site", stdout=self.stdout)
        cache.clear()
        self.stdout.write(self.style.SUCCESS(f"Removed {count} demo objects; neutral homepage and menus restored."))
