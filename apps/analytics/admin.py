"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import DailyPageView

admin.site.register(DailyPageView, list_display=("date", "path", "views"))
