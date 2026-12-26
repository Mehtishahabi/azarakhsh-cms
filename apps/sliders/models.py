from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import AuthoredModel


class Slider(AuthoredModel):
    class Display(models.TextChoices):
        FULLSCREEN = "fullscreen", "تمام‌صفحه"
        HERO = "hero", "Hero"
        CAROUSEL = "carousel", "کاروسل کارت‌ها"
        TABS = "tabs", "تب‌دار (مشابه مرجع)"

    class Transition(models.TextChoices):
        SLIDE = "slide", "لغزش"
        FADE = "fade", "محوشدن"

    title = models.CharField("عنوان مدیریتی", max_length=150)
    display = models.CharField("نوع نمایش", max_length=12, choices=Display.choices, default=Display.HERO)
    height = models.CharField("ارتفاع", max_length=10, default="80vh", choices=[("100vh", "تمام ارتفاع"), ("80vh", "۸۰٪"), ("60vh", "۶۰٪"), ("480px", "۴۸۰px"), ("auto", "خودکار")])
    mobile_height = models.CharField("ارتفاع موبایل", max_length=10, default="70vh", choices=[("100vh", "تمام ارتفاع"), ("70vh", "۷۰٪"), ("50vh", "۵۰٪"), ("auto", "خودکار")])
    speed = models.PositiveIntegerField("سرعت انتقال (ms)", default=700, validators=[MinValueValidator(150), MaxValueValidator(3000)])
    autoplay = models.BooleanField("پخش خودکار", default=True)
    loop = models.BooleanField("تکرار", default=True)
    transition = models.CharField("نوع انتقال", max_length=10, choices=Transition.choices, default=Transition.FADE)
    show_pagination = models.BooleanField("نمایش نقاط صفحه‌بندی", default=True)
    show_arrows = models.BooleanField("نمایش فلش‌ها", default=True)
    overlay = models.BooleanField("لایه تیره روی رسانه", default=True)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "اسلایدر"
        verbose_name_plural = "اسلایدرها"
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title

    def live_slides(self):
        return self.slides.filter(is_published=True).select_related("media", "poster", "mobile_media").order_by("order", "id")


class Slide(models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", "تصویر"
        VIDEO = "video", "ویدیو"

    POSITIONS = [("start", "راست"), ("center", "وسط"), ("end", "چپ"), ("bottom-start", "پایین راست"), ("bottom-center", "پایین وسط")]

    slider = models.ForeignKey(Slider, on_delete=models.CASCADE, related_name="slides")
    media_type = models.CharField("نوع رسانه", max_length=10, choices=MediaType.choices, default=MediaType.IMAGE)
    media = models.ForeignKey("media_library.MediaAsset", null=True, on_delete=models.SET_NULL, related_name="+", verbose_name="فایل رسانه")
    poster = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="تصویر Poster", limit_choices_to={"kind": "image"})
    mobile_media = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="رسانه اختصاصی موبایل")
    tab_label = models.CharField("برچسب تب", max_length=40, blank=True, help_text="برای اسلایدر تب‌دار")
    eyebrow = models.CharField("روتیتر", max_length=80, blank=True)
    title = models.CharField("عنوان", max_length=150, blank=True)
    description = models.TextField("توضیح", blank=True, max_length=500)
    cta_text = models.CharField("متن دکمه", max_length=50, blank=True)
    cta_link = models.CharField("لینک دکمه", max_length=500, blank=True)
    text_position = models.CharField("موقعیت متن", max_length=15, choices=POSITIONS, default="start")
    text_color = models.CharField("رنگ متن", max_length=10, default="light", choices=[("light", "روشن"), ("dark", "تیره")])
    overlay_opacity = models.PositiveSmallIntegerField("شفافیت لایه (%)", default=35, validators=[MaxValueValidator(90)])
    duration = models.PositiveIntegerField("مدت نمایش (ms)", default=6000, validators=[MinValueValidator(2000), MaxValueValidator(60000)])
    video_autoplay = models.BooleanField("پخش خودکار ویدیو", default=True)
    video_muted = models.BooleanField("بی‌صدا", default=True)
    video_loop = models.BooleanField("تکرار ویدیو", default=True)
    is_published = models.BooleanField("منتشرشده", default=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "اسلاید"
        verbose_name_plural = "اسلایدها"
        ordering = ["order", "id"]

    def __str__(self):
        return self.title or f"اسلاید {self.pk}"

    def clean(self):
        from apps.core.validators import validate_link

        if self.media and self.media.kind != self.media_type:
            raise ValidationError({"media": "نوع فایل انتخاب‌شده با نوع رسانه اسلاید مطابقت ندارد."})
        if self.mobile_media and self.mobile_media.kind not in ("image", "video"):
            raise ValidationError({"mobile_media": "رسانه موبایل باید تصویر یا ویدیو باشد."})
        if self.cta_link:
            validate_link(self.cta_link)
        if self.media_type == self.MediaType.VIDEO and self.video_autoplay and not self.video_muted:
            raise ValidationError({"video_muted": "مرورگرها فقط ویدیوهای بی‌صدا را خودکار پخش می‌کنند."})
