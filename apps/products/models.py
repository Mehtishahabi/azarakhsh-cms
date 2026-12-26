from django.db import models
from django.urls import reverse

from apps.core.models import AuthoredModel, HeroFieldsMixin, PublishableModel, SeoFieldsMixin
from apps.core.sanitizer import sanitize_html


def image_fk(verbose):
    return models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name=verbose, limit_choices_to={"kind": "image"})


class ProductCategory(AuthoredModel, SeoFieldsMixin, HeroFieldsMixin):
    name = models.CharField("نام", max_length=120)
    slug = models.SlugField("Slug", max_length=120, unique=True, allow_unicode=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children", verbose_name="دسته والد")
    description = models.TextField("توضیحات", blank=True)
    image = image_fk("تصویر")
    video = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="ویدیوی معرفی", limit_choices_to={"kind": "video"})
    is_active = models.BooleanField("فعال", default=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "دسته‌بندی محصول"
        verbose_name_plural = "دسته‌بندی‌های محصول"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("products:category", args=[self.slug])


class Product(PublishableModel, SeoFieldsMixin):
    name = models.CharField("نام محصول", max_length=200)
    slug = models.SlugField("Slug", max_length=200, unique=True, allow_unicode=True)
    category = models.ForeignKey(ProductCategory, null=True, blank=True, on_delete=models.SET_NULL, related_name="products", verbose_name="دسته‌بندی")
    short_description = models.TextField("توضیح کوتاه", max_length=500, blank=True)
    description = models.TextField("توضیح کامل", blank=True)
    applications = models.TextField("کاربردها", blank=True)
    benefits = models.TextField("مزایا", blank=True)
    main_image = image_fk("تصویر اصلی")
    video = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="ویدیوی محصول", limit_choices_to={"kind": "video"})
    catalog = models.ForeignKey("media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="فایل کاتالوگ / PDF", limit_choices_to={"kind": "document"})
    related_products = models.ManyToManyField("self", blank=True, symmetrical=False, verbose_name="محصولات مرتبط")
    is_featured = models.BooleanField("محصول ویژه", default=False)
    order = models.PositiveIntegerField("ترتیب", default=0)
    cta_consultation = models.BooleanField("دکمه درخواست مشاوره", default=True)
    cta_catalog = models.BooleanField("دکمه درخواست کاتالوگ", default=True)

    class Meta:
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"
        ordering = ["order", "-created_at"]
        permissions = [("publish_product", "انتشار محصول"), ("unpublish_product", "لغو انتشار محصول"), ("approve_product", "تأیید محصول"), ("export_product", "خروجی محصولات")]
        indexes = [models.Index(fields=["status", "order"])]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("products:detail", args=[self.slug])

    def save(self, *args, **kwargs):
        self.description = sanitize_html(self.description)
        self.applications = sanitize_html(self.applications)
        self.benefits = sanitize_html(self.benefits)
        super().save(*args, **kwargs)


class ProductFeature(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="features")
    title = models.CharField("ویژگی", max_length=150)
    icon = models.CharField("آیکون", max_length=20, default="check")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "ویژگی محصول"
        verbose_name_plural = "ویژگی‌های محصول"


class ProductSpecification(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="specifications")
    name = models.CharField("نام مشخصه", max_length=120)
    value = models.CharField("مقدار", max_length=200)
    unit = models.CharField("واحد", max_length=40, blank=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "مشخصه فنی"
        verbose_name_plural = "مشخصات فنی"

    def __str__(self):
        return f"{self.name}: {self.value} {self.unit}".strip()


class ProductMedia(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="gallery")
    media = models.ForeignKey("media_library.MediaAsset", on_delete=models.CASCADE, related_name="+", verbose_name="رسانه")
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "رسانه محصول"
        verbose_name_plural = "گالری محصول"
        constraints = [models.UniqueConstraint(fields=["product", "media"], name="uniq_product_media")]
