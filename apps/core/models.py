"""Shared abstract models: timestamps, authorship, publishing workflow, SEO fields, singletons."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین ویرایش", auto_now=True)

    class Meta:
        abstract = True


class AuthoredModel(TimeStampedModel):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+", verbose_name="ایجادکننده",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+", verbose_name="آخرین ویرایش‌کننده",
    )

    class Meta:
        abstract = True


class Status(models.TextChoices):
    DRAFT = "draft", "پیش‌نویس"
    PENDING = "pending", "در انتظار بررسی"
    APPROVED = "approved", "تأییدشده"
    PUBLISHED = "published", "منتشرشده"
    ARCHIVED = "archived", "بایگانی"


class PublishableQuerySet(models.QuerySet):
    def live(self):
        """Visible to the public: published and publish time reached (scheduled publishing)."""
        now = timezone.now()
        return self.filter(status=Status.PUBLISHED).filter(
            models.Q(publish_at__isnull=True) | models.Q(publish_at__lte=now)
        )


class PublishableModel(AuthoredModel):
    status = models.CharField("وضعیت", max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True)
    publish_at = models.DateTimeField(
        "زمان انتشار", null=True, blank=True, db_index=True,
        help_text="برای انتشار زمان‌بندی‌شده، زمانی در آینده وارد کنید.",
    )
    published_at = models.DateTimeField("تاریخ اولین انتشار", null=True, blank=True)

    objects = PublishableQuerySet.as_manager()

    class Meta:
        abstract = True

    @property
    def is_live(self):
        return self.status == Status.PUBLISHED and (self.publish_at is None or self.publish_at <= timezone.now())

    @property
    def is_scheduled(self):
        return self.status == Status.PUBLISHED and self.publish_at is not None and self.publish_at > timezone.now()

    def mark_published(self):
        self.status = Status.PUBLISHED
        now = timezone.now()
        if not self.published_at and (self.publish_at is None or self.publish_at <= now):
            # Future publish_at: published_at is filled in by the publish_scheduled job.
            self.published_at = self.publish_at or now


class HeroFieldsMixin(models.Model):
    """Per-object page header (hero) appearance. "default" defers to the listing/site default."""

    HERO_STYLES = [("default", "پیش‌فرض"), ("classic", "ساده (عنوان + مسیر صفحه)"), ("visual", "تصویری (تصویر/ویدیو تمام‌عرض با عنوان شیشه‌ای)"), ("none", "بدون سربرگ")]
    HERO_HEIGHTS = [("full", "بلند (مشابه مرجع)"), ("medium", "متوسط"), ("short", "کوتاه")]
    hero_style = models.CharField("سبک سربرگ صفحه", max_length=10, choices=HERO_STYLES, default="default", blank=True)
    hero_media = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                   verbose_name="تصویر/ویدیو سربرگ", limit_choices_to={"kind__in": ["image", "video"]})
    hero_mobile_media = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                          verbose_name="تصویر/ویدیو سربرگ موبایل", limit_choices_to={"kind__in": ["image", "video"]})
    hero_height = models.CharField("ارتفاع سربرگ تصویری", max_length=10, choices=HERO_HEIGHTS, default="medium", blank=True)

    HERO_FIELDS = ["hero_style", "hero_media", "hero_mobile_media", "hero_height"]

    class Meta:
        abstract = True


class SeoFieldsMixin(models.Model):
    """Per-object SEO metadata. Empty values fall back to sensible defaults at render time."""

    ROBOTS_CHOICES = [
        ("index,follow", "index, follow"),
        ("noindex,follow", "noindex, follow"),
        ("index,nofollow", "index, nofollow"),
        ("noindex,nofollow", "noindex, nofollow"),
    ]
    seo_title = models.CharField("عنوان سئو", max_length=70, blank=True)
    meta_description = models.CharField("توضیحات متا", max_length=170, blank=True)
    meta_robots = models.CharField("Meta Robots", max_length=20, choices=ROBOTS_CHOICES, default="index,follow")
    canonical_url = models.URLField("Canonical URL", blank=True)
    og_title = models.CharField("عنوان Open Graph", max_length=95, blank=True)
    og_description = models.CharField("توضیحات Open Graph", max_length=200, blank=True)
    og_image = models.ForeignKey(
        "media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+", verbose_name="تصویر اشتراک‌گذاری", limit_choices_to={"kind": "image"},
    )
    twitter_card = models.CharField(
        "Twitter Card", max_length=20, default="summary_large_image",
        choices=[("summary", "summary"), ("summary_large_image", "summary_large_image")],
    )
    focus_keyword = models.CharField("کلمه کلیدی کانونی (راهنمای داخلی)", max_length=80, blank=True)
    include_in_sitemap = models.BooleanField("نمایش در Sitemap", default=True)

    SEO_FIELDS = ["seo_title", "meta_description", "meta_robots", "canonical_url", "og_title", "og_description", "og_image", "twitter_card", "focus_keyword", "include_in_sitemap"]

    class Meta:
        abstract = True

    @property
    def is_indexable(self):
        return not self.meta_robots.startswith("noindex")


class SingletonModel(models.Model):
    """Exactly one row (pk=1). Use ``Model.load()``."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        from django.core.cache import cache

        cache.delete(self.cache_key())

    def delete(self, *args, **kwargs):
        raise ValidationError("این تنظیمات قابل حذف نیست.")

    @classmethod
    def cache_key(cls):
        return f"singleton:{cls._meta.label_lower}"

    @classmethod
    def load(cls):
        from django.core.cache import cache

        obj = cache.get(cls.cache_key())
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set(cls.cache_key(), obj, 300)
        return obj


def unique_slugify(instance, value, slug_field="slug", queryset=None, max_length=None):
    """Unicode-safe unique slug (Persian letters allowed)."""
    field = instance._meta.get_field(slug_field)
    max_length = max_length or field.max_length
    base = slugify(value, allow_unicode=True)[: max_length - 6] or "item"
    queryset = queryset if queryset is not None else instance.__class__._default_manager.all()
    if instance.pk:
        queryset = queryset.exclude(pk=instance.pk)
    slug, n = base, 2
    while queryset.filter(**{slug_field: slug}).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class DemoObject(models.Model):
    """Registry of objects created by `load_reference_demo` so they can be removed in one step."""

    content_type = models.ForeignKey("contenttypes.ContentType", on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "محتوای نمایشی"
        verbose_name_plural = "محتوای نمایشی"
        constraints = [models.UniqueConstraint(fields=["content_type", "object_id"], name="uniq_demo_object")]

    @classmethod
    def track(cls, obj):
        from django.contrib.contenttypes.models import ContentType

        cls.objects.get_or_create(content_type=ContentType.objects.get_for_model(obj), object_id=obj.pk)
        return obj
