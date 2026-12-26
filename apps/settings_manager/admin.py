"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import FontFamily, FontFile, SiteSettings, SocialLink, ThemeSettings

for m in (SiteSettings, ThemeSettings, SocialLink, FontFamily, FontFile):
    admin.site.register(m)
