from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    class Action(models.TextChoices):
        CREATE = "create", "ایجاد"
        UPDATE = "update", "ویرایش"
        DELETE = "delete", "حذف"
        PUBLISH = "publish", "انتشار"
        UNPUBLISH = "unpublish", "لغو انتشار"
        STATUS = "status", "تغییر وضعیت"
        RESTORE = "restore", "بازگردانی نسخه"
        LOGIN = "login", "ورود"
        LOGIN_FAILED = "login_failed", "ورود ناموفق"
        LOGOUT = "logout", "خروج"
        PERMISSION = "permission", "تغییر دسترسی"
        EXPORT = "export", "خروجی گرفتن"
        SETTINGS = "settings", "تغییر تنظیمات"
        DOWNLOAD = "download", "دانلود فایل خصوصی"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="کاربر")
    username = models.CharField(max_length=150, blank=True)
    action = models.CharField("عملیات", max_length=20, choices=Action.choices, db_index=True)
    model_label = models.CharField("نوع محتوا", max_length=100, blank=True, db_index=True)
    object_id = models.CharField(max_length=64, blank=True)
    object_repr = models.CharField("محتوا", max_length=250, blank=True)
    changes = models.JSONField("تغییرات", default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField("زمان", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "گزارش فعالیت"
        verbose_name_plural = "گزارش فعالیت‌ها"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.username} {self.get_action_display()} {self.object_repr}"


def log(request_or_user, action, obj=None, changes=None, repr_text=None):
    from apps.core.ratelimit import client_ip

    user, ip = request_or_user, None
    if hasattr(request_or_user, "user"):
        user, ip = request_or_user.user, client_ip(request_or_user)
    user = user if getattr(user, "is_authenticated", False) else None
    return AuditLog.objects.create(
        user=user, username=getattr(user, "username", "") or "", action=action,
        model_label=obj._meta.verbose_name if obj is not None else "",
        object_id=str(getattr(obj, "pk", "") or ""), object_repr=(repr_text or str(obj or ""))[:250],
        changes=changes or {}, ip_address=ip,
    )


def diff(before, after_obj, fields):
    """Field-level before/after map for audit trail."""
    out = {}
    for f in fields:
        old, new = before.get(f), getattr(after_obj, f, None)
        if hasattr(new, "pk"):
            new = new.pk
        if str(old) != str(new):
            out[f] = {"from": str(old)[:300], "to": str(new)[:300]}
    return out
