import os
import uuid

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


def media_upload_to(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"library/{instance.kind}/{uuid.uuid4().hex[:2]}/{uuid.uuid4().hex}{ext}"


def variant_upload_to(instance, filename):
    return f"library/variants/{uuid.uuid4().hex[:2]}/{filename}"


class MediaFolder(models.Model):
    name = models.CharField("نام", max_length=100)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="children", verbose_name="پوشه والد")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "دسته‌بندی رسانه"
        verbose_name_plural = "دسته‌بندی‌های رسانه"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["parent", "name"], name="uniq_media_folder_name")]

    def __str__(self):
        return f"{self.parent} / {self.name}" if self.parent_id else self.name


class MediaAsset(TimeStampedModel):
    class Kind(models.TextChoices):
        IMAGE = "image", "تصویر"
        VIDEO = "video", "ویدیو"
        AUDIO = "audio", "صوت"
        DOCUMENT = "document", "سند"

    kind = models.CharField("نوع", max_length=10, choices=Kind.choices, db_index=True)
    file = models.FileField("فایل", upload_to=media_upload_to, max_length=255)
    original_name = models.CharField("نام فایل اصلی", max_length=255, blank=True)
    title = models.CharField("عنوان", max_length=200)
    alt_text = models.CharField("متن جایگزین (Alt)", max_length=250, blank=True)
    caption = models.CharField("زیرنویس", max_length=300, blank=True)
    description = models.TextField("توضیحات", blank=True)
    folder = models.ForeignKey(MediaFolder, null=True, blank=True, on_delete=models.SET_NULL, related_name="assets", verbose_name="دسته‌بندی")
    mime_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveBigIntegerField("حجم (بایت)", default=0)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    sha256 = models.CharField(max_length=64, db_index=True, editable=False)
    thumbnail = models.ImageField(upload_to=variant_upload_to, blank=True, max_length=255)
    webp_file = models.FileField(upload_to=variant_upload_to, blank=True, max_length=255)
    responsive_images = models.JSONField(default=list, blank=True, editable=False)
    optimized_video = models.FileField(upload_to=variant_upload_to, blank=True, max_length=255)
    video_optimization_checked = models.BooleanField(default=False, editable=False)
    poster = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="تصویر Poster", limit_choices_to={"kind": "image"})
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="آپلودکننده")

    class Meta:
        verbose_name = "رسانه"
        verbose_name_plural = "رسانه‌ها"
        ordering = ["-created_at"]
        permissions = [("manage_media_settings", "مدیریت تنظیمات فایل‌ها")]
        indexes = [models.Index(fields=["kind", "-created_at"])]

    def __str__(self):
        return self.title

    @property
    def url(self):
        return self.file.url if self.file else ""

    @property
    def playback_url(self):
        return self.optimized_video.url if self.kind == self.Kind.VIDEO and self.optimized_video else self.url

    @property
    def thumb_url(self):
        if self.thumbnail:
            return self.thumbnail.url
        if self.kind == self.Kind.IMAGE:
            return self.url
        if self.poster_id and self.poster:
            return self.poster.thumb_url
        return ""

    @property
    def is_image(self):
        return self.kind == self.Kind.IMAGE

    @property
    def is_video(self):
        return self.kind == self.Kind.VIDEO

    def delete_files(self):
        from django.core.files.storage import default_storage

        for variant in self.responsive_images:
            if variant.get("name"):
                default_storage.delete(variant["name"])
        for f in (self.file, self.thumbnail, self.webp_file, self.optimized_video):
            if f:
                f.storage.delete(f.name)
