import os
import uuid

from django.core.files.storage import FileSystemStorage
from django.db import models
from django.urls import reverse
from django.utils.functional import LazyObject

from apps.contacts.models import SubmissionBase
from apps.core.models import PublishableModel, SeoFieldsMixin
from apps.core.sanitizer import sanitize_html


class PrivateStorage(LazyObject):
    """Resumes live outside MEDIA_ROOT and are only served through a permission-checked view."""

    def _setup(self):
        from django.conf import settings

        self._wrapped = FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)


private_storage = PrivateStorage()


def resume_upload_to(instance, filename):
    return f"resumes/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class CareerPosition(PublishableModel, SeoFieldsMixin):
    EMPLOYMENT = [("full_time", "تمام‌وقت"), ("part_time", "پاره‌وقت"), ("contract", "قراردادی"), ("internship", "کارآموزی")]
    title = models.CharField("عنوان موقعیت", max_length=150)
    slug = models.SlugField("Slug", max_length=150, unique=True, allow_unicode=True)
    department = models.CharField("واحد", max_length=100, blank=True)
    location = models.CharField("محل کار", max_length=100, blank=True)
    employment_type = models.CharField("نوع همکاری", max_length=15, choices=EMPLOYMENT, default="full_time")
    summary = models.TextField("خلاصه", max_length=500, blank=True)
    description = models.TextField("شرح موقعیت", blank=True)
    requirements = models.TextField("شرایط احراز", blank=True)
    is_open = models.BooleanField("پذیرش درخواست", default=True)
    deadline = models.DateField("مهلت ارسال", null=True, blank=True)

    class Meta:
        verbose_name = "فرصت شغلی"
        verbose_name_plural = "فرصت‌های شغلی"
        ordering = ["-created_at"]
        permissions = [("publish_careerposition", "انتشار فرصت شغلی"), ("unpublish_careerposition", "لغو انتشار فرصت شغلی")]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("careers:detail", args=[self.slug])

    def save(self, *args, **kwargs):
        self.description = sanitize_html(self.description)
        self.requirements = sanitize_html(self.requirements)
        super().save(*args, **kwargs)


class CareerApplication(SubmissionBase):
    position = models.ForeignKey(CareerPosition, null=True, blank=True, on_delete=models.SET_NULL, related_name="applications", verbose_name="موقعیت شغلی")
    full_name = models.CharField("نام و نام خانوادگی", max_length=120)
    phone = models.CharField("شماره تماس", max_length=20)
    email = models.EmailField("ایمیل")
    description = models.TextField("توضیحات", max_length=5000, blank=True)
    resume = models.FileField("رزومه", upload_to=resume_upload_to, storage=private_storage)
    resume_original_name = models.CharField(max_length=255, blank=True)

    class Meta(SubmissionBase.Meta):
        verbose_name = "درخواست استخدام"
        verbose_name_plural = "درخواست‌های استخدام"
        permissions = [("export_careerapplication", "خروجی درخواست‌های استخدام"), ("download_resume", "دانلود رزومه")]

    def __str__(self):
        return f"{self.full_name} - {self.position or 'عمومی'}"

    def delete(self, *args, **kwargs):
        if self.resume:
            self.resume.storage.delete(self.resume.name)
        return super().delete(*args, **kwargs)
