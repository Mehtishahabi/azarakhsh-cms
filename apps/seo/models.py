from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import AuthoredModel, SingletonModel


class SEOSettings(SingletonModel):
    default_title_suffix = models.CharField("پسوند عنوان صفحات", max_length=80, default=" | هورشید تابان انرژی پایدار")
    default_meta_description = models.CharField("توضیحات متای پیش‌فرض", max_length=170, blank=True)
    default_og_image = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="تصویر اشتراک‌گذاری پیش‌فرض", limit_choices_to={"kind": "image"})
    twitter_site = models.CharField("حساب X/Twitter (@...)", max_length=50, blank=True)
    organization_schema_enabled = models.BooleanField("نمایش Schema سازمان", default=True)
    robots_extra = models.TextField(
        "قوانین اضافه Robots.txt", blank=True,
        help_text="فقط دستورات User-agent / Allow / Disallow / Crawl-delay پذیرفته می‌شوند.",
    )
    block_all_crawlers = models.BooleanField("جلوگیری از ایندکس کل سایت (محیط آزمایشی)", default=False)
    google_site_verification = models.CharField("کد تأیید Google", max_length=100, blank=True)
    bing_site_verification = models.CharField("کد تأیید Bing", max_length=100, blank=True)

    class Meta:
        verbose_name = "تنظیمات سئو"
        verbose_name_plural = "تنظیمات سئو"
        permissions = [("manage_seo", "مدیریت تنظیمات سئو")]

    ROBOTS_ALLOWED = ("user-agent:", "allow:", "disallow:", "crawl-delay:", "#")

    def clean(self):
        for line in self.robots_extra.splitlines():
            s = line.strip().lower()
            if s and not s.startswith(self.ROBOTS_ALLOWED):
                raise ValidationError({"robots_extra": f"دستور نامعتبر: {line.strip()}"})


def normalize_path(value):
    value = (value or "").strip()
    if not value.startswith("/") or value.startswith("//"):
        raise ValidationError("مسیر باید با / شروع شود.")
    return value.split("#")[0]


class RedirectRule(AuthoredModel):
    old_path = models.CharField("آدرس قدیمی", max_length=500, unique=True)
    new_url = models.CharField("آدرس جدید", max_length=500)
    redirect_type = models.PositiveSmallIntegerField("نوع", choices=[(301, "301 دائمی"), (302, "302 موقت")], default=301)
    is_active = models.BooleanField("فعال", default=True)
    hits = models.PositiveIntegerField("تعداد استفاده", default=0, editable=False)

    class Meta:
        verbose_name = "ریدایرکت"
        verbose_name_plural = "ریدایرکت‌ها"
        ordering = ["old_path"]

    def __str__(self):
        return f"{self.old_path} → {self.new_url}"

    def clean(self):
        from django.conf import settings

        self.old_path = normalize_path(self.old_path)
        target = (self.new_url or "").strip()
        parsed = urlparse(target)
        if parsed.scheme or parsed.netloc or target.startswith("//"):
            # Absolute targets only allowed to our own domain (no open redirect).
            own = urlparse(settings.SITE_URL).netloc
            if parsed.scheme not in ("http", "https") or parsed.netloc != own:
                raise ValidationError({"new_url": "ریدایرکت به دامنه خارجی مجاز نیست؛ از مسیر داخلی استفاده کنید."})
            target_path = parsed.path or "/"
        else:
            if not target.startswith("/"):
                raise ValidationError({"new_url": "آدرس جدید باید با / شروع شود."})
            target_path = target.split("?")[0]
        if target_path == self.old_path:
            raise ValidationError({"new_url": "آدرس مبدأ و مقصد یکسان است (حلقه)."})
        # Follow the chain to detect loops.
        seen, current = {self.old_path}, target_path
        for _ in range(20):
            nxt = RedirectRule.objects.filter(old_path=current, is_active=True).exclude(pk=self.pk).values_list("new_url", flat=True).first()
            if not nxt:
                break
            current = urlparse(nxt).path or nxt
            if current in seen:
                raise ValidationError({"new_url": "این ریدایرکت یک حلقه ایجاد می‌کند."})
            seen.add(current)
