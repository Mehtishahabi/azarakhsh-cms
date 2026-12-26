import json

from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase
from django.urls import reverse

from apps.cms.models import Page, PageSection
from apps.cms.rendering import render_sections
from apps.cms.sections import REGISTRY

from .helpers import PASSWORD, init_site, make_user


class CustomCodeSectionTests(TestCase):
    def setUp(self):
        init_site()
        self.page = Page.objects.create(title="تست", slug="cc-test")
        self.st = REGISTRY["custom_code"]

    def data(self, **kw):
        d = self.st.initial()
        d.update(html='<h3 class="t">{{ title }}</h3><div>{{ body|raw }}</div><ul>{{#items}}<li>{{ title }}</li>{{/items}}</ul>{{ root }}',
                 css="{{ root }} .t{color:{{ color }}}", js="root.dataset.ok = vars.title;",
                 variables=[{"key": "title", "kind": "text", "value": "<b>سلام</b>"},
                            {"key": "body", "kind": "richtext", "value": "<p>x</p><script>alert(1)</script>"},
                            {"key": "color", "kind": "color", "value": "#ff0000"}])
        d.update(kw)
        return d

    def test_render_substitutes_and_escapes(self):
        cleaned = self.st.clean(self.data())
        html = render_sections([{"id": 7, "type": "custom_code", "data": cleaned, "style": {}}], RequestFactory().get("/"))
        self.assertIn("&lt;b&gt;سلام&lt;/b&gt;", html)
        self.assertNotIn("alert(1)", html)  # richtext variable is sanitized
        self.assertIn('id="cc-7"', html)
        self.assertIn("#cc-7 .t{color:#ff0000}", html)
        self.assertIn("root.dataset.ok = vars.title;", html)

    def test_no_django_template_execution(self):
        cleaned = self.st.clean(self.data(html="{% load static %}{{ request.user }}"))
        html = render_sections([{"id": 1, "type": "custom_code", "data": cleaned, "style": {}}], RequestFactory().get("/"))
        self.assertIn("{% load static %}{{ request.user }}", html)

    def test_script_breakout_neutralized(self):
        cleaned = self.st.clean(self.data(js="var a='</script><b>';"))
        html = render_sections([{"id": 1, "type": "custom_code", "data": cleaned, "style": {}}], RequestFactory().get("/"))
        self.assertIn("<\/script><b>", html)

    def test_invalid_variable_keys(self):
        for bad in ("1abc", "root", "a-b"):
            with self.assertRaises(ValidationError):
                self.st.clean(self.data(variables=[{"key": bad, "kind": "text", "value": "x"}]))
        with self.assertRaises(ValidationError):
            self.st.clean(self.data(variables=[{"key": "c", "kind": "color", "value": "red;}body{x"}]))

    def test_permission_required(self):
        editor = make_user("cm", role="Content Manager")
        self.client.login(username="cm", password=PASSWORD)
        r = self.client.post(reverse("dashboard:section_add", args=[self.page.pk]), {"section_type": "custom_code"})
        self.assertEqual(r.status_code, 403)
        section = PageSection.objects.create(page=self.page, section_type="custom_code", admin_name="cc", data=self.st.clean(self.data()), order=1)
        r = self.client.post(reverse("dashboard:section_edit", args=[self.page.pk, section.pk]), {"data": json.dumps(self.data(js="evil()")), "admin_name": "x"})
        self.assertEqual(r.status_code, 403)
        self.assertNotIn("custom_code", self.client.get(reverse("dashboard:page_builder", args=[self.page.pk])).content.decode())

        make_user("admin2", role="Site Administrator")
        self.client.login(username="admin2", password=PASSWORD)
        r = self.client.post(reverse("dashboard:section_add", args=[self.page.pk]), {"section_type": "custom_code"})
        self.assertEqual(r.status_code, 302)


class SectionCustomCssTests(TestCase):
    def setUp(self):
        init_site()
        self.page = Page.objects.create(title="تست", slug="css-test")
        st = REGISTRY["text"]
        self.section = PageSection.objects.create(page=self.page, section_type="text", admin_name="t", data=st.clean({"title": "x"}), order=1)

    def test_scoped_css_rendered(self):
        d = {"id": 5, "type": "text", "data": self.section.data, "style": {"custom_css": "{{ root }} .card{color:red}</style><script>"}}
        html = render_sections([d], RequestFactory().get("/"))
        self.assertIn('id="sx-5"', html)
        self.assertIn("#sx-5 .card{color:red}", html)
        self.assertNotIn("</style><script>", html)

    def test_css_requires_permission(self):
        make_user("cm", role="Content Manager")
        self.client.login(username="cm", password=PASSWORD)
        self.client.post(reverse("dashboard:section_edit", args=[self.page.pk, self.section.pk]),
                         {"data": json.dumps(self.section.data), "admin_name": "t", "background": "default", "text_tone": "auto",
                          "alignment": "start", "spacing": "md", "animation": "fade-up", "custom_css": "body{display:none}"})
        self.section.refresh_from_db()
        self.assertEqual(self.section.custom_css, "")
