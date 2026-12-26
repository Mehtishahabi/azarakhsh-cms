from django.contrib.auth.models import AbstractUser, Group
from django.db import models


class User(AbstractUser):
    phone = models.CharField("شماره تماس", max_length=20, blank=True)
    job_title = models.CharField("سمت", max_length=100, blank=True)
    # Incremented to invalidate every active session of this user.
    session_version = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"
        permissions = [("manage_roles", "مدیریت نقش‌ها و مجوزها"), ("view_security_reports", "مشاهده گزارش‌های امنیتی")]

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    def invalidate_sessions(self):
        self.session_version += 1
        self.save(update_fields=["session_version"])


class Role(models.Model):
    """Metadata attached to a Django Group, which carries the actual permissions."""

    group = models.OneToOneField(Group, on_delete=models.CASCADE, related_name="role", verbose_name="گروه")
    title = models.CharField("عنوان نقش", max_length=100)
    description = models.TextField("توضیحات", blank=True)
    is_system = models.BooleanField("نقش سیستمی", default=False, help_text="نقش‌های سیستمی قابل حذف نیستند.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "نقش"
        verbose_name_plural = "نقش‌ها"
        ordering = ["id"]

    def __str__(self):
        return self.title
