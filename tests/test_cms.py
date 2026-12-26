from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.blog.models import Article
from apps.cms.models import Page, PageSection
from apps.cms.sections import REGISTRY
from apps.contacts.models import ContactSubmission
from apps.core.jalali import format_jalali, gregorian_to_jalali
from apps.core.sanitizer import sanitize_html
from apps.navigation.models import Menu, MenuItem
from apps.products.models import Product
from apps.seo.models import RedirectRule
from apps.settings_manager.models import SiteSettings, ThemeSettings

from .helpers import PASSWORD, form_token, init_site, make_user


class SanitizerTests(TestCase):
    def test_strips_scripts_and_handlers(self):
        out = sanitize_html('<p onclick="x()">hi<script>alert(1)</script></p><img src="javascript:alert(1)" onerror="x"><a href="javascript:evil()">l</a><iframe src="//e"></iframe>')
        self.assertNotIn("script", out)
        self.assertNotIn("onclick", out)
        self.assertNotIn("onerror", out)
        self.assertNotIn("javascript", out)
        self.assertNotIn("iframe", out)
        self.assertIn("<p>hi</p>", out)

    def test_keeps_allowed_markup_and_closes_tags(self):
        out = sanitize_html('<h2>T</h2><ul><li><strong>a</li></ul><a href="https://x.com" target="_blank">x</a>')
        self.assertIn("<h2>T</h2>", out)
        self.assertIn('rel="noopener noreferrer"', out)
        self.assertEqual(out.count("<strong>"), out.count("</strong>"))

    def test_template_syntax_is_inert(self):
        self.assertEqual(sanitize_html("{{ settings.SECRET_KEY }}"), "{{ settings.SECRET_KEY }}")


class SectionSchemaTests(TestCase):
    def test_required_and_link_validation(self):
        st = REGISTRY["hero_image"]
        with self.assertRaises(ValidationError) as ctx:
            st.clean({"cta_link": "javascript:alert(1)"})
        self.assertIn("image", ctx.exception.message_dict)
        self.assertIn("cta_link", ctx.exception.message_dict)

    def test_invalid_choice_and_list_limits(self):
        with self.assertRaises(ValidationError):
            REGISTRY["full_image"].clean({"image": 1, "ratio": "999/1"})
        items = [{"value": "1", "label": "x"}] * 20
        with self.assertRaises(ValidationError):
            REGISTRY["statistics"].clean({"items": items})

    def test_card_text_align_choice(self):
        items = [{"image": 1, "title": "t"}]
        for key in ("story_carousel", "banner_carousel"):
            self.assertEqual(REGISTRY[key].clean({"items": items, "text_align": "right"})["text_align"], "right")
            self.assertEqual(REGISTRY[key].clean({"items": items})["text_align"], "auto")
            with self.assertRaises(ValidationError):
                REGISTRY[key].clean({"items": items, "text_align": "justify;color:red"})

    def test_richtext_sanitized_in_schema(self):
        data = REGISTRY["rich_text"].clean({"body": "<p>ok</p><script>x</script>"})
        self.assertEqual(data["body"], "<p>ok</p>")

    def test_every_registered_type_has_template(self):
        from django.template.loader import get_template

        for st in REGISTRY.values():
            get_template("components/sections/" + st.template)


@override_settings(ALLOWED_HOSTS=["testserver"])
class PublishingTests(TestCase):
    def setUp(self):
        init_site()
        cache.clear()

    def test_draft_changes_do_not_leak_until_publish(self):
        page = Page.objects.get(system_key="about")
        page.publish()
        section = page.sections.first()
        section.data = {"title": "", "body": "<p>نسخه جدید</p>", "narrow": True}
        section.save()
        self.assertNotIn("نسخه جدید", self.client.get("/about/").content.decode())
        page.refresh_from_db()
        self.assertTrue(page.has_unpublished_changes)
        page.publish()
        self.assertIn("نسخه جدید", self.client.get("/about/").content.decode())

    def test_revision_restore(self):
        page = Page.objects.get(system_key="faq")
        page.publish()
        rev = page.revisions.first()
        page.sections.all().delete()
        rev.restore(make_user("r", superuser=True))
        self.assertEqual(page.sections.count(), 1)

    def test_scheduled_publishing(self):
        a = Article.objects.create(title="آینده", slug="future", body="<p>x</p>", status="published", publish_at=timezone.now() + timedelta(hours=1))
        a.mark_published()
        a.save()
        self.assertIsNone(a.published_at)
        self.assertEqual(self.client.get("/blog/future/").status_code, 404)
        Article.objects.filter(pk=a.pk).update(publish_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get("/blog/future/").status_code, 200)
        call_command("publish_scheduled", stdout=StringIO())
        a.refresh_from_db()
        self.assertIsNotNone(a.published_at)

    def test_editor_cannot_publish_or_alter_live_article(self):
        make_user("ed", role="Editor")
        self.client.login(username="ed", password=PASSWORD)
        r = self.client.post("/dashboard/articles/new/", {"title": "مقاله ویرایشگر", "kind": "article", "body": "<p>x</p>", "show_toc": "on", "order": 0,
                                                          "meta_robots": "index,follow", "twitter_card": "summary_large_image", "include_in_sitemap": "on"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:800])
        art = Article.objects.get(title="مقاله ویرایشگر")
        self.assertEqual(self.client.post(f"/dashboard/articles/{art.pk}/status/publish/").status_code, 403)
        self.assertEqual(self.client.post(f"/dashboard/articles/{art.pk}/status/submit/").status_code, 302)
        art.refresh_from_db()
        self.assertEqual(art.status, "pending")
        art.status = "published"
        art.save()
        r = self.client.post(f"/dashboard/articles/{art.pk}/", {"title": "تغییر غیرمجاز", "kind": "article", "order": 0, "meta_robots": "index,follow", "twitter_card": "summary"})
        self.assertEqual(r.status_code, 403)

    def test_toc_and_reading_time(self):
        a = Article.objects.create(title="t", slug="t", body="<h2>بخش اول</h2><p>" + "کلمه " * 450 + "</p><h3>زیر</h3>")
        self.assertEqual(a.reading_time, 3)
        self.assertEqual([h["level"] for h in a.table_of_contents()], [2, 3])
        self.assertIn('id="بخش-اول"', a.body)


@override_settings(ALLOWED_HOSTS=["testserver"])
class SeoTests(TestCase):
    def setUp(self):
        init_site()
        cache.clear()

    def test_sitemap_lists_only_live_indexable(self):
        Product.objects.create(name="محصول الف", slug="p-a", status="published")
        Product.objects.create(name="پیش‌نویس", slug="p-b", status="draft")
        Product.objects.create(name="noindex", slug="p-c", status="published", meta_robots="noindex,follow")
        xml = self.client.get("/sitemap-products.xml").content.decode()
        self.assertIn("/products/p-a/", xml)
        self.assertNotIn("/products/p-b/", xml)
        self.assertNotIn("/products/p-c/", xml)
        self.assertEqual(self.client.get("/sitemap.xml").status_code, 200)

    def test_robots(self):
        txt = self.client.get("/robots.txt").content.decode()
        self.assertIn("Disallow: /dashboard/", txt)
        self.assertIn("Sitemap:", txt)

    def test_product_schema_and_canonical(self):
        Product.objects.create(name="روغن آزمایشی", slug="oil", status="published", short_description="توضیح")
        html = self.client.get("/products/oil/").content.decode()
        self.assertIn('"@type": "Product"', html)
        self.assertIn('rel="canonical" href="http://localhost:8000/products/oil/"', html)
        self.assertIn('"@type": "BreadcrumbList"', html)

    def test_redirect_rules(self):
        RedirectRule.objects.create(old_path="/old/", new_url="/products/", redirect_type=301)
        cache.clear()
        r = self.client.get("/old/")
        self.assertEqual((r.status_code, r["Location"]), (301, "/products/"))

    def test_redirect_loop_and_open_redirect_rejected(self):
        RedirectRule.objects.create(old_path="/a/", new_url="/b/")
        with self.assertRaises(ValidationError):
            RedirectRule(old_path="/b/", new_url="/a/").full_clean()
        with self.assertRaises(ValidationError):
            RedirectRule(old_path="/c/", new_url="https://evil.example.com/").full_clean()
        with self.assertRaises(ValidationError):
            RedirectRule(old_path="/d/", new_url="/d/").full_clean()


@override_settings(ALLOWED_HOSTS=["testserver"])
class FormsAndNotificationTests(TestCase):
    def setUp(self):
        init_site()
        cache.clear()
        s = SiteSettings.objects.get(pk=1)
        s.notification_emails = "ops@example.com"
        s.save()

    def data(self, **kw):
        d = {"full_name": "علی رضایی", "phone": "۰۹۱۲۱۲۳۴۵۶۷", "email": "a@example.com", "subject": "سؤال", "message": "متن پیام",
             "form_token": form_token(), "consent": "on", "website": ""}
        d.update(kw)
        return d

    def test_contact_saved_and_notified(self):
        r = self.client.post("/contact/", self.data())
        self.assertEqual(r.status_code, 302)
        sub = ContactSubmission.objects.get()
        self.assertEqual(sub.phone, "09121234567")
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(ContactSubmission.objects.get().notification_sent)

    def test_honeypot_and_fast_submit_not_saved(self):
        self.client.post("/contact/", self.data(website="http://spam"))
        self.client.post("/contact/", self.data(form_token=form_token(age=0)))
        self.assertEqual(ContactSubmission.objects.count(), 0)

    def test_invalid_data_rejected(self):
        r = self.client.post("/contact/", self.data(phone="abc", consent=""))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(ContactSubmission.objects.count(), 0)

    def test_rate_limit(self):
        for _ in range(5):
            self.client.post("/contact/", self.data())
        r = self.client.post("/contact/", self.data())
        self.assertEqual(r.status_code, 429)
        self.assertEqual(ContactSubmission.objects.count(), 5)

    @override_settings(EMAIL_BACKEND="tests.test_cms.FailingBackend")
    def test_mail_failure_keeps_submission(self):
        self.assertEqual(self.client.post("/contact/", self.data()).status_code, 302)
        sub = ContactSubmission.objects.get()
        self.assertFalse(sub.notification_sent)

    def test_csv_export_requires_permission_and_escapes_formulas(self):
        ContactSubmission.objects.create(full_name="=HYPERLINK(1)", phone="1", subject="s", message="m")
        make_user("viewer", role="Viewer")
        self.client.login(username="viewer", password=PASSWORD)
        self.assertEqual(self.client.get("/dashboard/contacts/export/").status_code, 403)
        make_user("sup", role="Support Operator")
        self.client.login(username="sup", password=PASSWORD)
        r = self.client.get("/dashboard/contacts/export/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("'=HYPERLINK(1)", r.content.decode("utf-8-sig"))


class FailingBackend:
    def __init__(self, *a, **k):
        pass

    def send_messages(self, messages):
        raise ConnectionError("smtp down")


@override_settings(ALLOWED_HOSTS=["testserver"])
class ThemeMenuUserTests(TestCase):
    def setUp(self):
        init_site()
        cache.clear()

    def test_theme_rejects_invalid_color(self):
        t = ThemeSettings.objects.get(pk=1)
        t.color_primary = "red;}</style><script>"
        with self.assertRaises(ValidationError):
            t.full_clean()
        self.assertEqual(t.css_variables()["--color-primary"], "#087F5B")

    def test_menu_item_appears_and_hides_unpublished_targets(self):
        header = Menu.objects.get(location="header")
        MenuItem.objects.create(menu=header, title="لینک تست", link_type="url", url="/products/")
        cache.clear()
        html = self.client.get("/").content.decode()
        nav = html[html.index('class="menu-main"'):html.index("</nav>")]
        self.assertIn("لینک تست", nav)
        self.assertNotIn("درباره ما", nav)  # about page is still a draft → hidden from menu

    def test_menu_item_rejects_javascript_url(self):
        header = Menu.objects.get(location="header")
        with self.assertRaises(ValidationError):
            MenuItem(menu=header, title="x", link_type="url", url="javascript:alert(1)").full_clean()

    def test_create_user_and_assign_role(self):
        make_user("boss", role="Super Administrator", superuser=True)
        self.client.login(username="boss", password=PASSWORD)
        from django.contrib.auth.models import Group

        editor = Group.objects.get(name="Editor")
        r = self.client.post("/dashboard/users/new/", {"username": "newed", "password1": "Another-Str0ng-Pass", "password2": "Another-Str0ng-Pass",
                                                       "is_active": "on", "groups": [editor.pk]})
        self.assertEqual(r.status_code, 302)
        from apps.accounts.models import User

        u = User.objects.get(username="newed")
        self.assertTrue(u.is_staff)
        self.assertTrue(u.has_perm("blog.add_article"))
        self.assertFalse(u.has_perm("blog.publish_article"))

    def test_init_is_idempotent(self):
        before = (Page.objects.count(), PageSection.objects.count(), Menu.objects.count(), MenuItem.objects.count())
        init_site()
        self.assertEqual(before, (Page.objects.count(), PageSection.objects.count(), Menu.objects.count(), MenuItem.objects.count()))

    def test_developer_credit_superuser_only(self):
        make_user("sa", role="Site Administrator")
        self.client.login(username="sa", password=PASSWORD)
        self.assertEqual(self.client.get("/dashboard/settings/site/developer/").status_code, 403)
        self.assertIn("shahabsoftware.com", self.client.get("/").content.decode())


class JalaliTests(TestCase):
    def test_conversion(self):
        self.assertEqual(gregorian_to_jalali(2024, 3, 20), (1403, 1, 1))
        self.assertEqual(gregorian_to_jalali(2026, 10, 27), (1405, 8, 5))
        from datetime import date

        self.assertEqual(format_jalali(date(2024, 3, 20)), "۱ فروردین ۱۴۰۳")

    def test_overlay_ratio_filter(self):
        from apps.core.templatetags.fa import percent_to_ratio

        self.assertEqual(percent_to_ratio(35), "0.35")
        self.assertEqual(percent_to_ratio(500), "0.90")
        self.assertEqual(percent_to_ratio(None, 45), "0.45")
