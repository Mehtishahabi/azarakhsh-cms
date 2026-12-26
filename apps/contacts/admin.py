"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import ContactSubmission, CooperationRequest, FormSettings

admin.site.register(ContactSubmission, list_display=("full_name", "subject", "created_at", "is_read"))
admin.site.register(CooperationRequest)
admin.site.register(FormSettings)
