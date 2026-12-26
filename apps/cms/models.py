import copy

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone

from apps.core.models import AuthoredModel, HeroFieldsMixin, PublishableModel, SeoFieldsMixin, Status

from .sections import SECTION_CHOICES, get_section_type

RESERVED_SLUGS = {
    "dashboard", "admin", "accounts", "static", "media", "products", "blog", "careers", "projects",
    "contact", "cooperation", "search", "sitemap.xml", "robots.txt", "preview", "api", "theme.css", "private",
}

BACKGROUNDS = [("default", "پیش‌فرض"), ("white", "سفید"), ("surface", "کرم روشن"), ("primary", "سبز زمردی"), ("primary-dark", "سبز تیره"), ("secondary", "زرد زرین"), ("dark", "تیره")]
SPACING = [("none", "بدون فاصله"), ("sm", "کم"), ("md", "متوسط"), ("lg", "زیاد")]
ANIMATIONS = [("none", "بدون انیمیشن"), ("fade-up", "ظاهر شدن از پایین"), ("fade", "محو شدن"), ("zoom", "بزرگ‌نمایی ملایم"), ("slide-start", "لغزش از کنار")]


class Page(PublishableModel, SeoFieldsMixin, HeroFieldsMixin):
    class Kind(models.TextChoices):
        STANDARD = "standard", "صفحه محتوایی"
        HOME = "home", "صفحه اصلی"
        LEGAL = "legal", "صفحه حقوقی"

    title = models.CharField("عنوان صفحه", max_length=200)
    slug = models.SlugField("Slug", max_length=150, allow_unicode=True, help_text="بخشی از آدرس صفحه")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children", verbose_name="صفحه والد")
    path = models.CharField("مسیر", max_length=400, unique=True, editable=False)
    kind = models.CharField("نوع صفحه", max_length=10, choices=Kind.choices, default=Kind.STANDARD)
    summary = models.TextField("خلاصه (برای جست‌وجو و کارت‌ها)", blank=True, max_length=500)
    language = models.CharField("زبان", max_length=5, default="fa", choices=settings.LANGUAGES)
    show_breadcrumb = models.BooleanField("نمایش Breadcrumb", default=True)
    show_title = models.BooleanField("نمایش عنوان صفحه بالای محتوا", default=False)
    system_key = models.SlugField("کلید سیستمی", max_length=50, blank=True, help_text="برای صفحات پایه سیستم (غیرقابل ویرایش)")
    # Snapshot of sections rendered publicly; refreshed on publish so drafts never leak.
    published_sections = models.JSONField(default=list, blank=True, editable=False)
    has_unpublished_changes = models.BooleanField(default=False, editable=False)

    class Meta:
        verbose_name = "صفحه"
        verbose_name_plural = "صفحات"
        ordering = ["path"]
        permissions = [
            ("publish_page", "انتشار صفحه"), ("unpublish_page", "لغو انتشار صفحه"),
            ("approve_page", "تأیید صفحه"), ("export_page", "خروجی صفحات"),
            ("custom_code_page", "ویرایش بخش کد سفارشی (HTML/CSS/JS)"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["kind"], condition=models.Q(kind="home"), name="single_home_page"),
        ]

    def __str__(self):
        return self.title

    def build_path(self):
        if self.kind == self.Kind.HOME:
            return "/"
        prefix = self.parent.path if self.parent_id else "/"
        return f"{prefix}{self.slug}/"

    def clean(self):
        if self.kind != self.Kind.HOME:
            if not self.slug:
                raise ValidationError({"slug": "Slug الزامی است."})
            if not self.parent_id and self.slug in RESERVED_SLUGS:
                raise ValidationError({"slug": "این Slug برای سیستم رزرو شده است."})
        if self.parent_id:
            node = self.parent
            while node:
                if node.pk == self.pk:
                    raise ValidationError({"parent": "ساختار حلقوی صفحات مجاز نیست."})
                node = node.parent
        path = self.build_path()
        if Page.objects.exclude(pk=self.pk).filter(path=path).exists():
            raise ValidationError({"slug": "صفحه‌ای با این آدرس وجود دارد."})

    def save(self, *args, **kwargs):
        if self.kind == self.Kind.HOME and not self.slug:
            self.slug = "home"
        old_path = None
        if self.pk:
            old_path = Page.objects.filter(pk=self.pk).values_list("path", flat=True).first()
        self.path = self.build_path()
        super().save(*args, **kwargs)
        if old_path and old_path != self.path:
            for child in self.children.all():
                child.save()

    def get_absolute_url(self):
        return self.path

    # ---- sections & publishing
    def section_rows(self):
        return self.sections.order_by("order", "id")

    def draft_snapshot(self):
        return [s.as_dict() for s in self.section_rows() if s.is_active]

    @transaction.atomic
    def publish(self, user=None):
        self.published_sections = self.draft_snapshot()
        self.mark_published()
        self.has_unpublished_changes = False
        self.updated_by = user or self.updated_by
        self.save()
        PageRevision.capture(self, user, note="انتشار")

    def unpublish(self, user=None):
        self.status = Status.DRAFT
        self.updated_by = user or self.updated_by
        self.save(update_fields=["status", "updated_by", "updated_at"])

    def public_sections(self):
        return self.published_sections or []


class PageSection(AuthoredModel):
    page = models.ForeignKey(Page, on_delete=models.CASCADE, related_name="sections")
    section_type = models.CharField("نوع بخش", max_length=40, choices=SECTION_CHOICES)
    admin_name = models.CharField("نام مدیریتی", max_length=120)
    data = models.JSONField("محتوا", default=dict, blank=True)
    order = models.PositiveIntegerField("ترتیب", default=0, db_index=True)
    is_active = models.BooleanField("فعال", default=True)
    # Allowed appearance settings (choices only — no raw CSS)
    background = models.CharField("پس‌زمینه", max_length=15, choices=BACKGROUNDS, default="default")
    text_tone = models.CharField("رنگ متن", max_length=10, choices=[("auto", "خودکار"), ("dark", "تیره"), ("light", "روشن")], default="auto")
    alignment = models.CharField("تراز محتوا", max_length=10, choices=[("start", "راست‌چین"), ("center", "وسط‌چین"), ("end", "چپ‌چین")], default="start")
    spacing = models.CharField("فاصله عمودی", max_length=5, choices=SPACING, default="md")
    full_width = models.BooleanField("تمام عرض", default=False)
    animation = models.CharField("انیمیشن ورود", max_length=15, choices=ANIMATIONS, default="fade-up")
    anchor = models.SlugField("شناسه لنگر (#)", max_length=50, blank=True)
    hide_on_mobile = models.BooleanField("مخفی در موبایل", default=False)
    hide_on_desktop = models.BooleanField("مخفی در دسکتاپ", default=False)
    # Trusted raw CSS, editable only with cms.custom_code_page; scoped via {{ root }} at render time.
    custom_css = models.TextField("CSS سفارشی", max_length=50000, blank=True, help_text=(
        "از {{ root }} برای محدود کردن به همین بخش استفاده کنید؛ مثال: {{ root }} .product-card { border-radius: 24px; }"))

    STYLE_FIELDS = ["background", "text_tone", "alignment", "spacing", "full_width", "animation", "anchor", "hide_on_mobile", "hide_on_desktop", "custom_css"]

    class Meta:
        verbose_name = "بخش صفحه"
        verbose_name_plural = "بخش‌های صفحه"
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.admin_name} ({self.get_section_type_display()})"

    @property
    def type_def(self):
        return get_section_type(self.section_type)

    def validate_data(self):
        """Schema validation of content (called explicitly by the builder; not part of
        ModelForm cleaning, which only covers the appearance/meta fields)."""
        self.data = self.type_def.clean(self.data)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        Page.objects.filter(pk=self.page_id).update(has_unpublished_changes=True, updated_at=timezone.now())

    def delete(self, *args, **kwargs):
        page_id = self.page_id
        result = super().delete(*args, **kwargs)
        Page.objects.filter(pk=page_id).update(has_unpublished_changes=True)
        return result

    def as_dict(self):
        return {
            "id": self.pk, "type": self.section_type, "name": self.admin_name, "data": copy.deepcopy(self.data),
            "style": {f: getattr(self, f) for f in self.STYLE_FIELDS},
        }

    def referenced_media_ids(self):
        try:
            return self.type_def.media_ids(self.data)
        except ValidationError:
            return set()


class PageRevision(models.Model):
    page = models.ForeignKey(Page, on_delete=models.CASCADE, related_name="revisions")
    snapshot = models.JSONField()
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "نسخه صفحه"
        verbose_name_plural = "نسخه‌های صفحه"
        ordering = ["-created_at"]

    PAGE_FIELDS = ["title", "slug", "summary", "seo_title", "meta_description", "meta_robots", "canonical_url", "og_title", "og_description", "focus_keyword", "show_breadcrumb", "show_title"]

    @classmethod
    def capture(cls, page, user, note=""):
        snap = {"page": {f: getattr(page, f) for f in cls.PAGE_FIELDS}, "status": page.status,
                "sections": [s.as_dict() for s in page.section_rows()]}
        rev = cls.objects.create(page=page, snapshot=snap, note=note, created_by=user)
        # Keep history bounded.
        old = cls.objects.filter(page=page).values_list("pk", flat=True)[50:]
        cls.objects.filter(pk__in=list(old)).delete()
        return rev

    @transaction.atomic
    def restore(self, user):
        """Restores content as a draft; publishing remains a separate, permission-checked step."""
        page = self.page
        PageRevision.capture(page, user, note="قبل از بازگردانی")
        for f, v in self.snapshot.get("page", {}).items():
            if f != "slug":
                setattr(page, f, v)
        page.updated_by = user
        page.save()
        page.sections.all().delete()
        for i, s in enumerate(self.snapshot.get("sections", [])):
            style = {k: v for k, v in s.get("style", {}).items() if k in PageSection.STYLE_FIELDS}
            PageSection.objects.create(page=page, section_type=s["type"], admin_name=s.get("name") or s["type"],
                                       data=s.get("data", {}), order=i, is_active=True, created_by=user, updated_by=user, **style)
        Page.objects.filter(pk=page.pk).update(has_unpublished_changes=True)


class Project(PublishableModel, SeoFieldsMixin):
    title = models.CharField("عنوان", max_length=200)
    slug = models.SlugField("Slug", max_length=150, unique=True, allow_unicode=True)
    summary = models.TextField("خلاصه", max_length=500, blank=True)
    body = models.TextField("شرح کامل", blank=True)
    cover = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="تصویر شاخص", limit_choices_to={"kind": "image"})
    gallery = models.ManyToManyField("media_library.MediaAsset", blank=True, related_name="+", verbose_name="گالری")
    location = models.CharField("محل", max_length=150, blank=True)
    year = models.CharField("سال", max_length=10, blank=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "پروژه"
        verbose_name_plural = "پروژه‌ها"
        ordering = ["order", "-created_at"]
        permissions = [("publish_project", "انتشار پروژه"), ("unpublish_project", "لغو انتشار پروژه")]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("cms:project_detail", args=[self.slug])

    def save(self, *args, **kwargs):
        from apps.core.sanitizer import sanitize_html

        self.body = sanitize_html(self.body)
        super().save(*args, **kwargs)


class ListingHero(HeroFieldsMixin):
    """Header appearance for fixed (non-CMS) listing routes such as /products/ or /blog/."""

    KEYS = [("products", "محصولات (و دسته‌بندی‌ها)"), ("blog", "مقالات و اخبار"), ("projects", "پروژه‌ها"), ("careers", "فرصت‌های شغلی"),
            ("contact", "تماس با ما"), ("cooperation", "همکاری با ما"), ("search", "جست‌وجو")]
    key = models.CharField("صفحه", max_length=20, choices=KEYS, unique=True)
    title = models.CharField("عنوان جایگزین (اختیاری)", max_length=120, blank=True)
    subtitle = models.CharField("زیرعنوان جایگزین (اختیاری)", max_length=250, blank=True)

    class Meta:
        verbose_name = "سربرگ صفحه فهرست"
        verbose_name_plural = "سربرگ صفحات فهرست"
        ordering = ["key"]

    def __str__(self):
        return self.get_key_display()
