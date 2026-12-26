"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "username", "action", "model_label", "object_repr")
    list_filter = ("action",)
    search_fields = ("username", "object_repr")

    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False
