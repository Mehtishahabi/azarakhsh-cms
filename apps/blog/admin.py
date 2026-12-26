"""Django admin is a backup tool; the main panel is /dashboard/."""
from django.contrib import admin

from .models import Article, ArticleCategory, ArticleTag

admin.site.register(ArticleCategory)
admin.site.register(ArticleTag)
admin.site.register(Article, list_display=("title", "status", "published_at"))
