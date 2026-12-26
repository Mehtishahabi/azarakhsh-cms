"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import Page, PageRevision, PageSection, Project

admin.site.register(Page, list_display=("title", "path", "status"))
admin.site.register(PageSection, list_display=("admin_name", "page", "section_type", "order"))
admin.site.register(PageRevision)
admin.site.register(Project)
