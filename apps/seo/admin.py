"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import RedirectRule, SEOSettings

admin.site.register(SEOSettings)
admin.site.register(RedirectRule, list_display=("old_path", "new_url", "redirect_type", "is_active"))
