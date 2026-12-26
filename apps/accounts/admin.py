"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from django.contrib.auth.admin import UserAdmin

from .models import Role, User

admin.site.register(User, UserAdmin)
admin.site.register(Role)
