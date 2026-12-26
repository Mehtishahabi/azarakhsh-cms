"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import Slide, Slider

admin.site.register(Slider)
admin.site.register(Slide)
