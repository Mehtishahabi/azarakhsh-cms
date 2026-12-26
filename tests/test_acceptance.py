"""Critical acceptance scenario (spec §34) executed end-to-end through the real HTTP endpoints."""
import json

from django.test import TestCase, override_settings

from apps.cms.models import Page, PageSection
from apps.media_library.models import MediaAsset
from apps.sliders.models import Slide, Slider

from .helpers import PASSWORD, init_site, make_user, mp4_file, png_file


@override_settings(ALLOWED_HOSTS=["testserver"])
class AcceptanceScenarioTest(TestCase):
    def setUp(self):
        init_site()
        self.admin = make_user("admin", role="Super Administrator", superuser=True)
        self.editor = make_user("editor", role="Editor")

    def upload(self, f):
        r = self.client.post("/dashboard/media/upload/", {"files": [f]}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(r.status_code, 200, r.content)
        result = r.json()["results"][0]
        self.assertTrue(result["ok"], result)
        return result["id"]

    def save_section(self, page, section, data, **style):
        payload = {"data": json.dumps(data), "admin_name": section.admin_name, "is_active": "on", "background": "default", "text_tone": "auto",
                   "alignment": "start", "spacing": "md", "animation": "fade-up", "anchor": ""}
        payload.update(style)
        r = self.client.post(f"/dashboard/pages/{page.pk}/sections/{section.pk}/", payload)
        self.assertEqual(r.status_code, 302, r.content.decode()[:2000])

    def add_section(self, page, stype):
        r = self.client.post(f"/dashboard/pages/{page.pk}/sections/add/", {"section_type": stype})
        self.assertEqual(r.status_code, 302)
        return page.sections.order_by("-id").first()

    def test_full_scenario(self):
        # 1. Admin logs in through the real login view
        r = self.client.post("/accounts/login/", {"username": "admin", "password": PASSWORD})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.get("/dashboard/").status_code, 200)

        # 2. Create a new page
        r = self.client.post("/dashboard/pages/new/", {"title": "صفحه آزمایشی", "slug": "test-page", "kind": "standard", "meta_robots": "index,follow",
                                                       "twitter_card": "summary_large_image", "show_breadcrumb": "on", "include_in_sitemap": "on"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:1500])
        page = Page.objects.get(slug="test-page")
        self.assertEqual(page.status, "draft")

        # 3-4. Hero Video with an uploaded video file + poster image
        video_id = self.upload(mp4_file())
        poster_id = self.upload(png_file("poster.png"))
        hero = self.add_section(page, "hero_video")
        self.save_section(page, hero, {"video": video_id, "poster": poster_id, "title": "تیتر ویدیویی", "subtitle": "زیرعنوان",
                                       "cta_text": "محصولات", "cta_link": "/products/", "text_position": "center", "overlay_opacity": 40, "height": "85vh"})

        # 5. Image + Text section
        image_id = self.upload(png_file("factory.png", color=(212, 166, 44)))
        img_text = self.add_section(page, "image_text")
        self.save_section(page, img_text, {"media": image_id, "title": "تصویر و متن", "body": "متن بخش دوم",
                                           "items": [{"icon": "leaf", "label": "ویژگی الف"}], "ratio": "4/5"})

        # 6. Slider with image + video slides, used in a mixed slider section
        r = self.client.post("/dashboard/sliders/new/", {"title": "اسلایدر آزمون", "display": "hero", "height": "80vh", "mobile_height": "70vh", "speed": 700,
                                                         "autoplay": "on", "loop": "on", "transition": "fade", "show_pagination": "on", "show_arrows": "on", "overlay": "on", "is_active": "on"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:1500])
        slider = Slider.objects.get(title="اسلایدر آزمون")
        slide_common = {"text_position": "start", "text_color": "light", "overlay_opacity": 30, "duration": 5000, "video_autoplay": "on", "video_muted": "on",
                        "video_loop": "on", "is_published": "on"}
        r = self.client.post(f"/dashboard/sliders/{slider.pk}/slides/new/", {**slide_common, "media_type": "image", "media": image_id, "title": "اسلاید تصویری"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:1500])
        r = self.client.post(f"/dashboard/sliders/{slider.pk}/slides/new/", {**slide_common, "media_type": "video", "media": video_id, "poster": poster_id, "title": "اسلاید ویدیویی"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:1500])
        self.assertEqual(Slide.objects.filter(slider=slider).count(), 2)
        mixed = self.add_section(page, "mixed_slider")
        self.save_section(page, mixed, {"slider": slider.pk, "title": "اسلایدر ترکیبی"})

        # 7. Reorder: slider first, then image/text, then hero
        order = [mixed.pk, img_text.pk, hero.pk]
        r = self.client.post(f"/dashboard/pages/{page.pk}/sections/reorder/", json.dumps(order), content_type="application/json")
        self.assertEqual(r.json(), {"ok": True})
        self.assertEqual(list(page.section_rows().values_list("pk", flat=True)), order)

        # 8. SEO title + meta description
        r = self.client.post(f"/dashboard/pages/{page.pk}/", {"title": "صفحه آزمایشی", "slug": "test-page", "kind": "standard", "meta_robots": "index,follow",
                                                             "twitter_card": "summary_large_image", "seo_title": "عنوان سئوی آزمایشی",
                                                             "meta_description": "توضیحات متای آزمایشی برای بررسی خروجی", "show_breadcrumb": "on", "include_in_sitemap": "on"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:1500])

        # Not public before publishing
        self.assertEqual(self.client.get("/test-page/").status_code, 404)

        # 9. Publish
        r = self.client.post(f"/dashboard/pages/{page.pk}/status/publish/")
        self.assertEqual(r.status_code, 302)
        page.refresh_from_db()
        self.assertEqual(page.status, "published")

        # 10. Public site shows it, in the chosen order, with SEO metadata
        self.client.logout()
        r = self.client.get("/test-page/")
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn("<title>عنوان سئوی آزمایشی", html)
        self.assertIn('content="توضیحات متای آزمایشی برای بررسی خروجی"', html)
        video = MediaAsset.objects.get(pk=video_id)
        self.assertIn(video.file.url, html)
        self.assertIn("اسلاید تصویری", html)
        self.assertIn("muted", html)
        self.assertIn("playsinline", html)
        self.assertLess(html.index("اسلایدر ترکیبی"), html.index("تصویر و متن"))
        self.assertLess(html.index("تصویر و متن"), html.index("تیتر ویدیویی"))

        # 11-12. Change primary brand color and see it in public output
        self.client.login(username="admin", password=PASSWORD)
        theme = {"color_primary": "#0A6E50", "color_primary_dark": "#065F46", "color_secondary": "#D4A62C", "color_background": "#FFFFFF",
                 "color_surface": "#FBF8F1", "color_muted": "#78716C", "color_text": "#1F2937", "base_font_size": 16, "heading_scale": "1.25",
                 "border_radius": 14, "container_width": 1280, "button_style": "pill"}
        r = self.client.post("/dashboard/settings/theme/", theme)
        self.assertEqual(r.status_code, 302, r.content.decode()[:1500])
        self.client.logout()
        self.assertIn("--color-primary:#0A6E50;", self.client.get("/test-page/").content.decode())

        # 13. A user without publish permission cannot publish
        self.client.login(username="editor", password=PASSWORD)
        self.save_section(page, hero, {"video": video_id, "title": "تغییر ویرایشگر", "text_position": "start", "overlay_opacity": 35, "height": "85vh"})
        r = self.client.post(f"/dashboard/pages/{page.pk}/status/publish/")
        self.assertEqual(r.status_code, 403)
        self.client.logout()
        public = self.client.get("/test-page/").content.decode()
        self.assertNotIn("تغییر ویرایشگر", public)  # draft edits never leak before publishing
        self.assertIn("تیتر ویدیویی", public)

    def test_homepage_structure_is_cms_driven(self):
        home = Page.objects.get(kind="home")
        types = list(home.section_rows().values_list("section_type", flat=True))
        self.assertEqual(types[:3], ["key_visual", "banner_carousel", "bento_grid"])
        self.assertIn("banner_single", types)
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn('dir="rtl"', r.content.decode())
        self.assertIn("data-key-visual", r.content.decode())
        self.assertTrue(PageSection.objects.filter(page=home).count() >= 8)
