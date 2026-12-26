from django.conf import settings
from django.db import models

from apps.core.models import SingletonModel, TimeStampedModel


class HandlingStatus(models.TextChoices):
    NEW = "new", "جدید"
    IN_PROGRESS = "in_progress", "در حال رسیدگی"
    DONE = "done", "رسیدگی‌شده"
    SPAM = "spam", "اسپم"


class SubmissionBase(TimeStampedModel):
    is_read = models.BooleanField("خوانده‌شده", default=False, db_index=True)
    handling_status = models.CharField("وضعیت رسیدگی", max_length=15, choices=HandlingStatus.choices, default=HandlingStatus.NEW, db_index=True)
    internal_note = models.TextField("یادداشت داخلی", blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="مسئول پیگیری")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    notification_sent = models.BooleanField(default=False)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class ContactSubmission(SubmissionBase):
    full_name = models.CharField("نام و نام خانوادگی", max_length=120)
    phone = models.CharField("شماره تماس", max_length=20)
    email = models.EmailField("ایمیل", blank=True)
    subject = models.CharField("موضوع", max_length=200)
    message = models.TextField("پیام", max_length=5000)
    product = models.ForeignKey("products.Product", null=True, blank=True, on_delete=models.SET_NULL, verbose_name="محصول مرتبط")
    request_type = models.CharField("نوع درخواست", max_length=20, default="contact", choices=[
        ("contact", "تماس عمومی"), ("consultation", "درخواست مشاوره"), ("catalog", "درخواست کاتالوگ"), ("info", "درخواست اطلاعات بیشتر"),
    ])

    class Meta(SubmissionBase.Meta):
        verbose_name = "پیام تماس"
        verbose_name_plural = "پیام‌های تماس"
        permissions = [("export_contactsubmission", "خروجی پیام‌های تماس")]

    def __str__(self):
        return f"{self.full_name} - {self.subject}"


class CooperationRequest(SubmissionBase):
    TYPES = [("supplier", "تأمین‌کننده"), ("distributor", "نمایندگی و توزیع"), ("customer", "مشتری عمده/صنعتی"), ("investment", "سرمایه‌گذاری"), ("other", "سایر")]
    cooperation_type = models.CharField("نوع همکاری", max_length=20, choices=TYPES)
    company_name = models.CharField("نام شرکت", max_length=150, blank=True)
    full_name = models.CharField("نام و نام خانوادگی", max_length=120)
    phone = models.CharField("شماره تماس", max_length=20)
    email = models.EmailField("ایمیل", blank=True)
    city = models.CharField("شهر", max_length=80, blank=True)
    message = models.TextField("توضیحات", max_length=5000)

    class Meta(SubmissionBase.Meta):
        verbose_name = "درخواست همکاری"
        verbose_name_plural = "درخواست‌های همکاری"
        permissions = [("export_cooperationrequest", "خروجی درخواست‌های همکاری")]

    def __str__(self):
        return f"{self.full_name} - {self.get_cooperation_type_display()}"


class FormSettings(SingletonModel):
    contact_enabled = models.BooleanField("فرم تماس فعال است", default=True)
    cooperation_enabled = models.BooleanField("فرم همکاری فعال است", default=True)
    contact_success_message = models.CharField("پیام موفقیت فرم تماس", max_length=250, default="پیام شما با موفقیت ثبت شد. همکاران ما به‌زودی با شما تماس می‌گیرند.")
    cooperation_success_message = models.CharField("پیام موفقیت فرم همکاری", max_length=250, default="درخواست همکاری شما ثبت شد.")
    application_success_message = models.CharField("پیام موفقیت فرم استخدام", max_length=250, default="درخواست شما ثبت شد. در صورت تناسب با شما تماس گرفته می‌شود.")
    privacy_consent_text = models.CharField("متن رضایت حریم خصوصی", max_length=300, default="با ارسال این فرم، با سیاست حفظ حریم خصوصی موافقت می‌کنم.")
    contact_subjects = models.TextField("موضوعات فرم تماس (هر خط یک مورد، اختیاری)", blank=True)

    class Meta:
        verbose_name = "تنظیمات فرم‌ها"
        verbose_name_plural = "تنظیمات فرم‌ها"
        permissions = [("manage_forms", "مدیریت تنظیمات فرم‌ها")]

    def subject_list(self):
        return [s.strip() for s in self.contact_subjects.splitlines() if s.strip()]
