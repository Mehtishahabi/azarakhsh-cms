"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import Product, ProductCategory, ProductSpecification

admin.site.register(ProductCategory)
admin.site.register(Product, list_display=("name", "status", "category"))
admin.site.register(ProductSpecification)
