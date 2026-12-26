"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import Menu, MenuItem

admin.site.register(Menu)
admin.site.register(MenuItem, list_display=("title", "menu", "link_type", "order"))
