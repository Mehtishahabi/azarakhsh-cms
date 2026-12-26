import json

from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.careers.models import CareerApplication, CareerPosition
from apps.cms.models import Page, PageSection

from .helpers import PASSWORD, init_site, make_user, png_file


@override_settings(ALLOWED_HOSTS=["testserver"])
class AccessControlTests(TestCase):
    def setUp(self):
        init_site()
        cache.clear()
        self.home = Page.objects.get(kind="home")
        self.other = Page.objects.get(system_key="about")

    def test_anonymous_redirected_to_login(self):
        r = self.client.get("/dashboard/pages/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/accounts/login/", r["Location"])

    def test_non_staff_user_forbidden(self):
        User.objects.create_user("plain", password=PASSWORD)
        self.client.login(username="plain", password=PASSWORD)
        self.assertEqual(self.client.get("/dashboard/").status_code, 403)

    def test_viewer_can_view_but_not_modify(self):
        make_user("viewer", role="Viewer")
        self.client.login(username="viewer", password=PASSWORD)
        self.assertEqual(self.client.get("/dashboard/pages/").status_code, 200)
        self.assertEqual(self.client.post("/dashboard/pages/new/", {"title": "x"}).status_code, 403)
        r = self.client.post(f"/dashboard/pages/{self.home.pk}/sections/add/", {"section_type": "text"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.get("/dashboard/users/").status_code, 403)
        self.assertEqual(self.client.get("/dashboard/settings/theme/").status_code, 403)

    def test_menu_hides_modules_without_permission(self):
        make_user("support", role="Support Operator")
        self.client.login(username="support", password=PASSWORD)
        html = self.client.get("/dashboard/").content.decode()
        self.assertIn("پیام‌های تماس", html)
        self.assertNotIn("/dashboard/users/", html)
        self.assertNotIn("/dashboard/settings/theme/", html)

    def test_idor_section_of_other_page(self):
        make_user("cm", role="Content Manager")
        self.client.login(username="cm", password=PASSWORD)
        section = self.home.sections.first()
        self.assertEqual(self.client.get(f"/dashboard/pages/{self.other.pk}/sections/{section.pk}/").status_code, 404)
        r = self.client.post(f"/dashboard/pages/{self.other.pk}/sections/{section.pk}/delete/")
        self.assertEqual(r.status_code, 404)
        self.assertTrue(PageSection.objects.filter(pk=section.pk).exists())
        # Reorder payload containing another page's section is rejected.
        ids = list(self.other.sections.values_list("pk", flat=True)) + [section.pk]
        r = self.client.post(f"/dashboard/pages/{self.other.pk}/sections/reorder/", json.dumps(ids), content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_privilege_escalation_blocked(self):
        make_user("siteadmin", role="Site Administrator")
        # Site admin has no user-management rights at all.
        self.client.login(username="siteadmin", password=PASSWORD)
        self.assertEqual(self.client.get("/dashboard/users/new/").status_code, 403)
        self.assertEqual(self.client.get("/dashboard/roles/").status_code, 403)

    def test_user_manager_cannot_grant_super_admin_or_edit_superuser(self):
        from django.contrib.auth.models import Group, Permission

        g = Group.objects.create(name="User Managers")
        g.permissions.set(Permission.objects.filter(codename__in=["view_user", "add_user", "change_user"]))
        mgr = make_user("mgr")
        mgr.groups.add(g)
        root = make_user("root", superuser=True)
        self.client.login(username="mgr", password=PASSWORD)
        super_group = Group.objects.get(name="Super Administrator")
        r = self.client.post("/dashboard/users/new/", {"username": "evil", "password1": "An0ther-Strong-Pass!", "password2": "An0ther-Strong-Pass!",
                                                       "is_active": "on", "groups": [super_group.pk]})
        self.assertEqual(r.status_code, 200)  # invalid choice → form re-rendered
        self.assertFalse(User.objects.filter(username="evil").exists())
        r = self.client.post(f"/dashboard/users/{root.pk}/", {"username": "root", "is_active": "on"})
        self.assertEqual(r.status_code, 403)

    def test_csrf_enforced(self):
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(c.post("/contact/", {"full_name": "x"}).status_code, 403)
        c.login(username=make_user("cm2", role="Content Manager").username, password=PASSWORD)
        self.assertEqual(c.post("/dashboard/pages/new/", {"title": "x"}).status_code, 403)

    def test_login_throttling(self):
        make_user("victim")
        for _ in range(5):
            self.client.post("/accounts/login/", {"username": "victim", "password": "wrong"})
        r = self.client.post("/accounts/login/", {"username": "victim", "password": PASSWORD})
        self.assertEqual(r.status_code, 429)
        self.assertTrue(AuditLog.objects.filter(action="login_failed").exists())

    def test_session_invalidation(self):
        user = make_user("sess", role="Viewer")
        self.client.login(username="sess", password=PASSWORD)
        self.assertEqual(self.client.get("/dashboard/").status_code, 200)
        user.invalidate_sessions()
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)

    def test_dashboard_headers(self):
        make_user("hv", role="Viewer")
        self.client.login(username="hv", password=PASSWORD)
        r = self.client.get("/dashboard/")
        self.assertEqual(r["X-Frame-Options"], "SAMEORIGIN")
        self.assertIn("noindex", r["X-Robots-Tag"])
        self.assertEqual(r["Cache-Control"], "no-store")


@override_settings(ALLOWED_HOSTS=["testserver"])
class PrivateFilesTests(TestCase):
    def setUp(self):
        init_site()
        from django.core.files.base import ContentFile

        pos = CareerPosition.objects.create(title="تکنسین", slug="tech", status="published")
        self.app = CareerApplication(position=pos, full_name="الف", phone="09120000000", email="a@example.com", resume_original_name="cv.pdf")
        self.app.resume.save("cv.pdf", ContentFile(b"%PDF-1.4 test"), save=True)

    def test_resume_not_under_media_and_requires_permission(self):
        self.assertNotIn("/media/", self.app.resume.path.replace("\\", "/").split("private")[0][-7:])
        url = f"/dashboard/applications/{self.app.pk}/resume/"
        self.assertEqual(self.client.get(url).status_code, 302)  # anonymous → login
        make_user("viewer2", role="Viewer")
        self.client.login(username="viewer2", password=PASSWORD)
        self.assertEqual(self.client.get(url).status_code, 403)
        make_user("support2", role="Support Operator")
        self.client.login(username="support2", password=PASSWORD)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])


@override_settings(ALLOWED_HOSTS=["testserver"])
class UploadValidationTests(TestCase):
    def setUp(self):
        init_site()
        make_user("media", role="Media Manager")
        self.client.login(username="media", password=PASSWORD)

    def post(self, f):
        return self.client.post("/dashboard/media/upload/", {"files": [f]}, HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()["results"][0]

    def test_valid_image_creates_variants(self):
        from apps.media_library.models import MediaAsset

        res = self.post(png_file())
        self.assertTrue(res["ok"])
        a = MediaAsset.objects.get(pk=res["id"])
        self.assertEqual((a.width, a.height), (64, 48))
        self.assertTrue(a.thumbnail and a.webp_file)

    def test_duplicate_detected(self):
        first = self.post(png_file("a.png"))
        second = self.post(png_file("b.png"))
        self.assertTrue(second["duplicate"])
        self.assertEqual(first["id"], second["id"])

    def test_fake_image_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.assertFalse(self.post(SimpleUploadedFile("x.jpg", b"<script>alert(1)</script>", content_type="image/jpeg"))["ok"])

    def test_html_disguised_as_video_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.assertFalse(self.post(SimpleUploadedFile("x.mp4", b"<html><script>alert(1)</script></html>" * 5, content_type="video/mp4"))["ok"])

    def test_executable_and_svg_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.assertFalse(self.post(SimpleUploadedFile("x.exe", b"MZ\x90\x00", content_type="application/octet-stream"))["ok"])
        self.assertFalse(self.post(SimpleUploadedFile("x.svg", b"<svg onload=alert(1)>", content_type="image/svg+xml"))["ok"])

    def test_resume_validation(self):
        from django import forms
        from django.core.files.uploadedfile import SimpleUploadedFile

        from apps.careers.forms import validate_resume

        with self.assertRaises(forms.ValidationError):
            validate_resume(SimpleUploadedFile("cv.pdf", b"MZ not a pdf"))
        self.assertEqual(validate_resume(SimpleUploadedFile("cv.pdf", b"%PDF-1.7 ok")), "pdf")
