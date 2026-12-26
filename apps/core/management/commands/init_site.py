"""Idempotent initialization: roles, singletons, menus, homepage structure and system pages.

Seeded texts are neutral placeholders (marked «نمونه» in admin names). No company facts,
certificates, capacities or contact details are invented — those must come from the client.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.management.commands.setup_roles import sync_roles
from apps.cms.models import Page, PageSection
from apps.contacts.models import FormSettings
from apps.navigation.models import Menu, MenuItem
from apps.seo.models import SEOSettings
from apps.settings_manager.models import SiteSettings, ThemeSettings
from apps.sliders.models import Slide, Slider

PLACEHOLDER = "<p>این بخش در انتظار دریافت اطلاعات تأییدشده از شرکت است. لطفاً محتوای واقعی را از پنل مدیریت جایگزین کنید.</p>"

SYSTEM_PAGES = [
    ("about", "درباره ما"), ("factory", "امکانات و زیرساخت‌های کارخانه"), ("production-process", "فرایند تولید"),
    ("quality", "کیفیت و کنترل کیفیت"), ("certificates", "گواهینامه‌ها و استانداردها"), ("faq", "سوالات متداول"),
    ("gallery", "گالری تصاویر"), ("video-gallery", "گالری ویدیو"), ("privacy", "سیاست حفظ حریم خصوصی"), ("terms", "قوانین و شرایط استفاده"),
]


def home_sections(slider):
    """Same section order/types as the reference homepage (docs/REFERENCE_ANALYSIS.md), neutral texts.
    Media are empty → branded placeholders until uploaded. `load_reference_demo` fills it with the reference content."""
    more = "بیشتر بدانید"
    return [
        ("key_visual", "[نمونه] Key visual ویدیویی", {"title": "هورشید تابان انرژی پایدار",
            "links": [{"label": "محصولات", "link": "/products/"}, {"label": "درباره ما", "link": "/about/"}, {"label": "کیفیت", "link": "/quality/"}, {"label": "تماس", "link": "/contact/"}],
            "videos": [], "audio": None, "show_controls": True}, {}),
        ("banner_carousel", "[نمونه] بنر کاروسل", {"section_title": "معرفی", "reverse": False, "items": [
            {"title": "عنوان اسلاید اول", "text": "متن معرفی کوتاه را از پنل مدیریت وارد کنید.", "cta_text": more, "cta_link": "/about/", "image": None, "mobile_image": None},
            {"title": "عنوان اسلاید دوم", "text": "متن معرفی کوتاه را از پنل مدیریت وارد کنید.", "cta_text": more, "cta_link": "/products/", "image": None, "mobile_image": None}]}, {}),
        ("bento_grid", "[نمونه] شبکه محصولات", {"section_title": "محصولات", "layout": "5a", "items": [
            {"label": f"دسته‌بندی {i}", "link": "/products/", "image": None, "video": None, "video2": None} for i in range(1, 5)] + [
            {"label": "همه محصولات", "link": "/products/", "image": None, "video": None, "video2": None}]}, {}),
        ("latest_articles", "آخرین مقالات", {"eyebrow": "", "title": "اخبار و مقالات", "subtitle": "", "category": None, "featured_only": False, "layout": "carousel", "limit": 6,
                                             "cta_text": "همه مقالات", "cta_link": "/blog/"}, {"background": "default"}),
        ("banner_single", "[نمونه] بنر ویدیویی", {"section_title": "تعهد ما", "align": "end", "media": None, "mobile_media": None, "poster": None,
                                                 "title": "کیفیت در هر مرحله", "text": "توضیح کوتاه درباره تعهدات شرکت را از پنل مدیریت وارد کنید.", "cta_text": more, "cta_link": "/quality/"}, {}),
        ("ingredients", "[نمونه] مواد اولیه", {"section_title": "درون کارخانه", "title": "فرایند تولید", "text": "شرح فرایند تولید را پس از تأیید از پنل مدیریت وارد کنید.",
                                              "cta_text": more, "cta_link": "/production-process/", "items": [], "decor1": None, "decor2": None}, {}),
        ("text_image_n3", "[نمونه] متن و تصویر", {"section_title": "درون کارخانه", "position": "start", "media": None, "title": "داستان ما",
                                                 "text": "تاریخچه و معرفی شرکت را پس از تأیید از پنل مدیریت وارد کنید.", "cta_text": more, "cta_link": "/about/"}, {}),
        ("banner_single", "[نمونه] بنر همکاری", {"section_title": "همکاری", "align": "start", "media": None, "mobile_media": None, "poster": None,
                                                "title": "با ما همکاری کنید", "text": "برای همکاری، نمایندگی یا دریافت مشاوره با ما در ارتباط باشید.", "cta_text": "درخواست همکاری", "cta_link": "/cooperation/"}, {}),
    ]


class Command(BaseCommand):
    help = "Initialize base data (safe to run repeatedly)."

    @transaction.atomic
    def handle(self, *args, **options):
        sync_roles(self.stdout)
        for model in (SiteSettings, ThemeSettings, SEOSettings, FormSettings):
            model.objects.get_or_create(pk=1)

        slider, created = Slider.objects.get_or_create(title="Hero صفحه اصلی", defaults={"display": Slider.Display.TABS, "height": "100vh", "transition": "fade"})
        if created:
            for i, label in enumerate(["کیفیت", "تولید", "پایداری", "محصولات"]):
                Slide.objects.create(slider=slider, media_type="video", media=None, tab_label=label, title=f"[نمونه] عنوان اسلاید {label}",
                                     description="ویدیو و متن این اسلاید را از پنل مدیریت › اسلایدرها تنظیم کنید.", cta_text="بیشتر بدانید", cta_link="/products/", order=i)

        home, created = Page.objects.get_or_create(kind=Page.Kind.HOME, defaults={"title": "صفحه اصلی", "slug": "home", "system_key": "home"})
        if created or not home.sections.exists():
            for i, (stype, name, data, style) in enumerate(home_sections(slider)):
                PageSection.objects.create(page=home, section_type=stype, admin_name=name, data=data, order=i + 1, animation="none", spacing="none", **style)
            home.publish()

        pages = {}
        for key, title in SYSTEM_PAGES:
            page, created = Page.objects.get_or_create(system_key=key, defaults={"title": title, "slug": key, "kind": Page.Kind.LEGAL if key in ("privacy", "terms") else Page.Kind.STANDARD, "show_title": True})
            if created:
                PageSection.objects.create(page=page, section_type="rich_text", admin_name="[نمونه] محتوای صفحه", data={"title": "", "body": PLACEHOLDER, "narrow": True}, order=1)
            pages[key] = page

        header, created = Menu.objects.get_or_create(location=Menu.Location.HEADER, defaults={"name": "منوی اصلی"})
        if created:
            items = [("محصولات", "route", {"route": "products:list"}), ("درباره ما", "page", {"page": pages["about"]}),
                     ("فرایند تولید", "page", {"page": pages["production-process"]}), ("کیفیت", "page", {"page": pages["quality"]}),
                     ("مقالات و اخبار", "route", {"route": "blog:list"}), ("تماس با ما", "route", {"route": "contacts:contact"})]
            for i, (title, lt, kw) in enumerate(items):
                MenuItem.objects.create(menu=header, title=title, link_type=lt, order=i, **kw)
        footer, created = Menu.objects.get_or_create(location=Menu.Location.FOOTER, defaults={"name": "منوی فوتر"})
        if created:
            col1 = MenuItem.objects.create(menu=footer, title="شرکت", link_type="url", url="/about/", order=0)
            col2 = MenuItem.objects.create(menu=footer, title="ارتباط با ما", link_type="route", route="contacts:contact", order=1)
            for i, (title, lt, kw) in enumerate([("درباره ما", "page", {"page": pages["about"]}), ("گواهینامه‌ها", "page", {"page": pages["certificates"]}), ("سوالات متداول", "page", {"page": pages["faq"]})]):
                MenuItem.objects.create(menu=footer, parent=col1, title=title, link_type=lt, order=i, **kw)
            for i, (title, lt, kw) in enumerate([("تماس با ما", "route", {"route": "contacts:contact"}), ("همکاری با ما", "route", {"route": "contacts:cooperation"}),
                                                 ("فرصت‌های شغلی", "route", {"route": "careers:list"}), ("حریم خصوصی", "page", {"page": pages["privacy"]}), ("قوانین", "page", {"page": pages["terms"]})]):
                MenuItem.objects.create(menu=footer, parent=col2, title=title, link_type=lt, order=i, **kw)
        legal, created = Menu.objects.get_or_create(location=Menu.Location.LEGAL, defaults={"name": "لینک‌های حقوقی"})
        if created:
            MenuItem.objects.create(menu=legal, title="حریم خصوصی", link_type="page", page=pages["privacy"], order=0)
            MenuItem.objects.create(menu=legal, title="قوانین و شرایط", link_type="page", page=pages["terms"], order=1)
        Menu.objects.get_or_create(location=Menu.Location.MOBILE, defaults={"name": "منوی موبایل (خالی = استفاده از منوی اصلی)", "is_active": False})

        from django.core.cache import cache

        cache.clear()
        self.stdout.write(self.style.SUCCESS("Site initialized."))
