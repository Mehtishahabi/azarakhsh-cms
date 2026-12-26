"""Reference-style sections, theme presets, audio uploads and the demo-content safeguards."""
import io
import json

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from apps.cms.models import Page
from apps.cms.sections import REGISTRY
from apps.core.models import DemoObject
from apps.products.models import ProductCategory
from apps.settings_manager.models import ThemeSettings

from .helpers import PASSWORD, init_site, make_user, mp4_file, png_file

N3_TYPES = ["key_visual", "banner_carousel", "bento_grid", "recipe_carousel", "banner_single", "ingredients", "text_image_n3", "story_carousel"]


@override_settings(ALLOWED_HOSTS=["testserver"])
class ReferenceSectionsTests(TestCase):
    def setUp(self):
        init_site()
        cache.clear()
        make_user("cm", role="Content Manager")
        self.client.login(username="cm", password=PASSWORD)

    def upload(self, f):
        r = self.client.post("/dashboard/media/upload/", {"files": [f]}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        return r.json()["results"][0]["id"]

    def test_default_homepage_uses_reference_structure(self):
        home = Page.objects.get(kind="home")
        types = list(home.section_rows().values_list("section_type", flat=True))
        self.assertEqual(types[:3], ["key_visual", "banner_carousel", "bento_grid"])
        html = self.client.get("/").content.decode()
        self.assertIn("n3-key-visual", html)
        self.assertIn("n3-bento", html)

    def test_reference_sections_editable_end_to_end(self):
        """Every reference section type is created, edited through the dashboard editor and rendered publicly."""
        video, image = self.upload(mp4_file()), self.upload(png_file())
        home = Page.objects.get(kind="home")
        home.sections.all().delete()
        payloads = {
            "key_visual": {"title": "تیتر ویدیویی", "links": [{"label": "محصولات", "link": "/products/"}], "videos": [{"video": video, "title": "v"}], "show_controls": True},
            "banner_carousel": {"section_title": "INITIATIVES", "items": [{"title": "کارت اول", "text": "متن", "cta_text": "بیشتر", "cta_link": "/about/", "image": image}]},
            "bento_grid": {"section_title": "PRODUCTS", "layout": "5a", "items": [{"label": "اسپرد", "link": "/products/", "video": video}, {"label": "همه", "image": image}]},
            "recipe_carousel": {"section_title": "Recipes", "columns": "3", "items": [{"image": image, "title": "دستور", "tag1_icon": "clock", "tag1": "۴۵ دقیقه", "tag2_icon": "", "tag2": "آسان"}]},
            "banner_single": {"section_title": "OUR ACTIONS", "align": "end", "media": video, "title": "اقدامات ما", "text": "متن", "cta_text": "بیشتر", "cta_link": "/"},
            "ingredients": {"section_title": "INSIDE", "title": "مواد اولیه", "items": [{"image": image, "label": "فندق"}]},
            "text_image_n3": {"section_title": "INSIDE", "position": "start", "media": image, "title": "میراث ما"},
            "story_carousel": {"section_title": "Stories", "items": [{"image": image, "title": "داستان یک", "text": "متن داستان", "link": "/blog/"}]},
        }
        meta = {"is_active": "on", "background": "default", "text_tone": "auto", "alignment": "start", "spacing": "md", "animation": "none", "anchor": ""}
        for stype in N3_TYPES:
            r = self.client.post(f"/dashboard/pages/{home.pk}/sections/add/", {"section_type": stype})
            self.assertEqual(r.status_code, 302)
            section = home.sections.order_by("-id").first()
            r = self.client.post(f"/dashboard/pages/{home.pk}/sections/{section.pk}/", {"data": json.dumps(payloads[stype]), "admin_name": stype, **meta})
            self.assertEqual(r.status_code, 302, f"{stype}: {r.content.decode()[:500]}")
        Page.objects.get(pk=home.pk).publish()
        self.client.logout()
        html = self.client.get("/").content.decode()
        for marker in ["تیتر ویدیویی", "n3-banner-carousel", "اسپرد", "۴۵ دقیقه", "اقدامات ما", "فندق", "میراث ما", "داستان یک"]:
            self.assertIn(marker, html)
        # "INSIDE" appears as a small title only once (consecutive duplicates hidden like the reference)
        self.assertEqual(html.count('class="n3-h2-title n3-container" dir="auto">INSIDE<'), 1)

    def test_select_allows_explicit_empty_choice(self):
        data = REGISTRY["recipe_carousel"].clean({"items": [{"image": 1, "title": "x", "tag1_icon": ""}]})
        self.assertEqual(data["items"][0]["tag1_icon"], "")

    def test_key_visual_requires_video(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            REGISTRY["key_visual"].clean({"title": "x", "videos": []})

    def test_audio_upload_sniffed(self):
        make_user("mm", role="Media Manager")
        self.client.login(username="mm", password=PASSWORD)
        ok = self.client.post("/dashboard/media/upload/", {"files": [SimpleUploadedFile("t.mp3", b"ID3\x04\x00" + b"\x00" * 64)]}, HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()["results"][0]
        bad = self.client.post("/dashboard/media/upload/", {"files": [SimpleUploadedFile("t2.mp3", b"<html>" * 20)]}, HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()["results"][0]
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["kind"], "audio")
        self.assertFalse(bad["ok"])


@override_settings(ALLOWED_HOSTS=["testserver"])
class ThemePresetAndDemoTests(TestCase):
    def setUp(self):
        init_site()
        cache.clear()

    def test_theme_preset_applies_and_requires_permission(self):
        make_user("ed", role="Editor")
        self.client.login(username="ed", password=PASSWORD)
        self.assertEqual(self.client.post("/dashboard/settings/theme/", {"preset": "reference"}).status_code, 403)
        make_user("sa", role="Site Administrator")
        self.client.login(username="sa", password=PASSWORD)
        self.assertEqual(self.client.post("/dashboard/settings/theme/", {"preset": "reference"}).status_code, 302)
        self.assertEqual(ThemeSettings.objects.get(pk=1).color_primary, "#E20019")
        self.client.logout()
        self.assertIn("--color-primary:#E20019;", self.client.get("/").content.decode())

    def test_demo_loader_refuses_in_production(self):
        with self.assertRaises(CommandError):
            call_command("load_reference_demo", stdout=io.StringIO())  # test settings run with DEBUG=False

    def test_demo_remove_deletes_tracked_objects_and_restores_neutral_home(self):
        cat = DemoObject.track(ProductCategory.objects.create(name="Spread", slug="spread"))
        home = Page.objects.get(kind="home")
        home.sections.all().delete()
        call_command("load_reference_demo", remove=True, stdout=io.StringIO())
        self.assertFalse(ProductCategory.objects.filter(pk=cat.pk).exists())
        self.assertFalse(DemoObject.objects.exists())
        self.assertEqual(home.section_rows().first().section_type, "key_visual")
        self.assertEqual(ThemeSettings.objects.get(pk=1).color_primary, "#087F5B")
