from django.db import models


class DailyPageView(models.Model):
    """Privacy-friendly aggregate: path + day + count. No IPs, cookies or user agents stored."""

    date = models.DateField(db_index=True)
    path = models.CharField(max_length=400)
    content_type = models.CharField(max_length=20, blank=True, help_text="page/article/product/...")
    views = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "بازدید روزانه"
        verbose_name_plural = "بازدیدهای روزانه"
        constraints = [models.UniqueConstraint(fields=["date", "path"], name="uniq_daily_path")]
        indexes = [models.Index(fields=["path", "date"])]
