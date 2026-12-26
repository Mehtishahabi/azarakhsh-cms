"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import MediaAsset, MediaFolder

admin.site.register(MediaFolder)
admin.site.register(MediaAsset, list_display=("title", "kind", "size", "created_at"), list_filter=("kind",), search_fields=("title",))
