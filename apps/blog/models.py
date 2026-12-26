import math
import re

from django.db import models
from django.urls import reverse
from django.utils.html import strip_tags
from django.utils.text import slugify

from apps.core.models import AuthoredModel, HeroFieldsMixin, PublishableModel, SeoFieldsMixin
from apps.core.sanitizer import sanitize_html


class ArticleCategory(AuthoredModel, SeoFieldsMixin, HeroFieldsMixin):
    name = models.CharField("نام", max_length=120)
    slug = models.SlugField("Slug", max_length=120, unique=True, allow_unicode=True)
    description = models.TextField("توضیحات", blank=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "دسته‌بندی مقاله"
        verbose_name_plural = "دسته‌بندی‌های مقاله"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("blog:category", args=[self.slug])


class ArticleTag(models.Model):
    name = models.CharField("نام", max_length=60, unique=True)
    slug = models.SlugField("Slug", max_length=80, unique=True, allow_unicode=True)

    class Meta:
        verbose_name = "برچسب"
        verbose_name_plural = "برچسب‌ها"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("blog:tag", args=[self.slug])


HEADING_RE = re.compile(r"<(h[2-4])([^>]*)>(.*?)</\1>", re.S | re.I)


class Article(PublishableModel, SeoFieldsMixin):
    class Kind(models.TextChoices):
        ARTICLE = "article", "مقاله"
        NEWS = "news", "خبر"

    title = models.CharField("عنوان", max_length=200)
    slug = models.SlugField("Slug", max_length=200, unique=True, allow_unicode=True)
    kind = models.CharField("نوع", max_length=10, choices=Kind.choices, default=Kind.ARTICLE)
    excerpt = models.TextField("خلاصه", max_length=500, blank=True)
    body = models.TextField("محتوا", blank=True)
    featured_image = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="تصویر شاخص", limit_choices_to={"kind": "image"})
    category = models.ForeignKey(ArticleCategory, null=True, blank=True, on_delete=models.SET_NULL, related_name="articles", verbose_name="دسته‌بندی")
    tags = models.ManyToManyField(ArticleTag, blank=True, related_name="articles", verbose_name="برچسب‌ها")
    author = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="articles", verbose_name="نویسنده")
    reading_time = models.PositiveSmallIntegerField("زمان مطالعه (دقیقه)", default=1, editable=False)
    related_articles = models.ManyToManyField("self", blank=True, symmetrical=False, verbose_name="مقالات مرتبط")
    is_featured = models.BooleanField("مقاله ویژه", default=False)
    show_toc = models.BooleanField("نمایش فهرست مطالب", default=True)
    order = models.IntegerField("اولویت نمایش", default=0, help_text="عدد بزرگ‌تر بالاتر نمایش داده می‌شود.")
    language = models.CharField("زبان", max_length=5, default="fa")
    view_count = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        verbose_name = "مقاله"
        verbose_name_plural = "مقالات"
        ordering = ["-order", "-publish_at", "-published_at", "-created_at"]
        permissions = [("publish_article", "انتشار مقاله"), ("unpublish_article", "لغو انتشار مقاله"), ("approve_article", "تأیید مقاله"), ("export_article", "خروجی مقالات")]
        indexes = [models.Index(fields=["status", "-published_at"])]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blog:detail", args=[self.slug])

    @property
    def display_date(self):
        return self.publish_at or self.published_at or self.created_at

    def save(self, *args, **kwargs):
        self.body, _ = self.with_heading_ids(sanitize_html(self.body))
        words = len(strip_tags(self.body).split())
        self.reading_time = max(1, math.ceil(words / 200))
        super().save(*args, **kwargs)

    @staticmethod
    def with_heading_ids(html):
        toc, used = [], set()

        def repl(m):
            tag, attrs, inner = m.group(1).lower(), m.group(2), m.group(3)
            text = strip_tags(inner).strip()
            base = slugify(text, allow_unicode=True)[:60] or "section"
            anchor, n = base, 2
            while anchor in used:
                anchor, n = f"{base}-{n}", n + 1
            used.add(anchor)
            toc.append({"level": int(tag[1]), "text": text, "id": anchor})
            attrs = re.sub(r'\s*id="[^"]*"', "", attrs)
            return f'<{tag}{attrs} id="{anchor}">{inner}</{tag}>'

        return HEADING_RE.sub(repl, html or ""), toc

    def table_of_contents(self):
        return self.with_heading_ids(self.body)[1]
