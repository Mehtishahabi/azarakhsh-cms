from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.settings_manager.models import SiteSettings, SocialLink

from apps.media_library.models import MediaAsset

from .helpers import PASSWORD, init_site, make_user, png_file


@override_settings(ALLOWED_HOSTS=["testserver"])
class HeaderFooterSettingsTests(TestCase):
    URL = "/dashboard/settings/site/header-footer/"

    def setUp(self):
        init_site()
        cache.clear()
        make_user("admin", superuser=True)
        self.client.login(username="admin", password=PASSWORD)

    def _post(self, **extra):
        site = SiteSettings.load()
        data = {
            "header_cta_text": "", "header_cta_url": "", "sticky_header": "on", "show_search_in_header": "on", "header_show_social": "on",
            "footer_about": "", "footer_logo": "", "copyright_text": site.copyright_text, "copyright_link_text": "", "copyright_link_url": "",
            "footer_show_social": "on", "social-TOTAL_FORMS": "1", "social-INITIAL_FORMS": "0", "social-MIN_NUM_FORMS": "0", "social-MAX_NUM_FORMS": "1000",
            "social-0-name": "", "social-0-icon": "link", "social-0-url": "", "social-0-order": "0", "social-0-is_active": "on", "social-0-show_in_header": "on",
        }
        data.update(extra)
        return self.client.post(self.URL, data)

    def test_add_social_icon_shows_in_header(self):
        r = self._post(**{"social-0-name": "اینستاگرام", "social-0-icon": "instagram", "social-0-url": "https://instagram.com/example",
                          "social-0-is_active": "on", "social-0-show_in_header": "on"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(SocialLink.objects.filter(icon="instagram", show_in_header=True).exists())
        cache.clear()
        self.assertContains(self.client.get("/"), 'class="header-socials__link" href="https://instagram.com/example"')

    def test_copyright_phrase_is_linked_and_escaped(self):
        r = self._post(copyright_text="کلیه حقوق برای <b>هورشید</b> محفوظ است.", copyright_link_text="هورشید", copyright_link_url="https://example.com")
        self.assertEqual(r.status_code, 302, r.context and r.context["form"].errors)
        html = SiteSettings.load().copyright_html()
        self.assertIn('<a href="https://example.com" target="_blank" rel="noopener">هورشید</a>', html)
        self.assertIn("&lt;b&gt;", html)

    def test_copyright_phrase_must_exist_and_link_is_validated(self):
        self.assertEqual(self._post(copyright_link_text="ناموجود", copyright_link_url="https://example.com").status_code, 200)
        self.assertEqual(self._post(copyright_link_text="", copyright_link_url="javascript:alert(1)").status_code, 200)

    def test_custom_icon_replaces_builtin_and_crud_edit_is_not_cached(self):
        link = SocialLink.objects.create(name="شبکه", icon="instagram", url="https://example.com/a")
        self.client.get("/")  # warm the socials cache
        asset = MediaAsset.objects.create(kind="image", file=png_file("ico.png"), title="ico")
        r = self.client.post(f"/dashboard/social/{link.pk}/", {"name": "شبکه", "icon": "telegram", "custom_icon": asset.pk,
                                                                     "url": "https://example.com/a", "is_active": "on", "show_in_header": "on", "order": "0"})
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get("/"), f'class="social-custom-icon" src="{asset.file.url}"')
