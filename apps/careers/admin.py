"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import CareerApplication, CareerPosition

admin.site.register(CareerPosition)
admin.site.register(CareerApplication, exclude=("resume",))
