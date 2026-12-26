from django.core.exceptions import ValidationError
from django.db import models
from django.urls import NoReverseMatch, reverse

from apps.core.models import TimeStampedModel

# Safe allowlist of built-in routes selectable in menus (no arbitrary URL names from input).
BUILTIN_ROUTES = [
    ("core:home", "صفحه اصلی"),
    ("products:list", "محصولات"),
    ("blog:list", "مقالات و اخبار"),
    ("cms:project_list", "پروژه‌ها"),
    ("careers:list", "فرصت‌های شغلی"),
    ("contacts:contact", "تماس با ما"),
    ("contacts:cooperation", "همکاری با ما"),
    ("core:search", "جست‌وجو"),
]


class Menu(TimeStampedModel):
    class Location(models.TextChoices):
        HEADER = "header", "منوی هدر"
        FOOTER = "footer", "منوی فوتر"
        MOBILE = "mobile", "منوی موبایل"
        LEGAL = "legal", "لینک‌های حقوقی پایین فوتر"
        OTHER = "other", "سایر"

    name = models.CharField("نام منو", max_length=100)
    location = models.CharField("محل نمایش", max_length=10, choices=Location.choices, default=Location.OTHER)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "منو"
        verbose_name_plural = "منوها"
        ordering = ["location", "name"]

    def __str__(self):
        return self.name

    def tree(self):
        items = [i for i in self.items.filter(is_active=True).select_related("page", "article", "product", "product_category").order_by("order", "id") if i.target_is_public()]
        by_parent = {}
        for item in items:
            by_parent.setdefault(item.parent_id, []).append(item)
        for item in items:
            item.children_list = by_parent.get(item.id, [])
        return by_parent.get(None, [])


class MenuItem(models.Model):
    class LinkType(models.TextChoices):
        PAGE = "page", "صفحه"
        ARTICLE = "article", "مقاله"
        PRODUCT = "product", "محصول"
        PRODUCT_CATEGORY = "product_category", "دسته‌بندی محصول"
        ROUTE = "route", "بخش‌های سایت"
        URL = "url", "لینک دلخواه"

    menu = models.ForeignKey(Menu, on_delete=models.CASCADE, related_name="items")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="children", verbose_name="آیتم والد")
    title = models.CharField("عنوان", max_length=100)
    link_type = models.CharField("نوع لینک", max_length=20, choices=LinkType.choices, default=LinkType.URL)
    page = models.ForeignKey("cms.Page", null=True, blank=True, on_delete=models.CASCADE, verbose_name="صفحه")
    article = models.ForeignKey("blog.Article", null=True, blank=True, on_delete=models.CASCADE, verbose_name="مقاله")
    product = models.ForeignKey("products.Product", null=True, blank=True, on_delete=models.CASCADE, verbose_name="محصول")
    product_category = models.ForeignKey("products.ProductCategory", null=True, blank=True, on_delete=models.CASCADE, verbose_name="دسته‌بندی محصول")
    route = models.CharField("بخش سایت", max_length=50, blank=True, choices=BUILTIN_ROUTES)
    url = models.CharField("آدرس", max_length=500, blank=True, help_text="مسیر داخلی مانند /about/ یا آدرس کامل https://")
    open_in_new_tab = models.BooleanField("باز شدن در تب جدید", default=False)
    nofollow = models.BooleanField("NoFollow", default=False)
    is_active = models.BooleanField("فعال", default=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "آیتم منو"
        verbose_name_plural = "آیتم‌های منو"
        ordering = ["order", "id"]

    def __str__(self):
        return self.title

    def clean(self):
        required = {"page": self.page_id, "article": self.article_id, "product": self.product_id,
                    "product_category": self.product_category_id, "route": self.route, "url": self.url}
        if not required.get(self.link_type):
            raise ValidationError({self.link_type: "برای این نوع لینک، مقصد را مشخص کنید."})
        if self.link_type == self.LinkType.URL:
            u = self.url.strip()
            if not (u.startswith("/") and not u.startswith("//")) and not u.startswith(("https://", "http://", "mailto:", "tel:")):
                raise ValidationError({"url": "آدرس باید با / یا https:// یا mailto: یا tel: شروع شود."})
        if self.parent_id:
            if self.parent_id == self.pk:
                raise ValidationError({"parent": "آیتم نمی‌تواند والد خودش باشد."})
            if self.parent.menu_id != self.menu_id:
                raise ValidationError({"parent": "آیتم والد باید در همین منو باشد."})
            node, depth = self.parent, 1
            while node.parent_id:
                if node.parent_id == self.pk:
                    raise ValidationError({"parent": "ساختار حلقوی مجاز نیست."})
                node, depth = node.parent, depth + 1
            if depth >= 3:
                raise ValidationError({"parent": "حداکثر سه سطح تودرتو مجاز است."})

    def target_is_public(self):
        """Hide links to unpublished pages/articles/products instead of rendering 404 links."""
        target = {"page": self.page, "article": self.article, "product": self.product}.get(self.link_type)
        if target is not None:
            return target.is_live
        if self.link_type == self.LinkType.PRODUCT_CATEGORY:
            return bool(self.product_category and self.product_category.is_active)
        if self.link_type == self.LinkType.ROUTE:
            from apps.settings_manager.models import SiteSettings

            site = SiteSettings.load()
            toggles = {"blog:list": site.enable_blog, "cms:project_list": site.enable_projects, "careers:list": site.enable_careers}
            return toggles.get(self.route, True)
        return True

    def get_url(self):
        try:
            if self.link_type == self.LinkType.PAGE and self.page:
                return self.page.get_absolute_url()
            if self.link_type == self.LinkType.ARTICLE and self.article:
                return self.article.get_absolute_url()
            if self.link_type == self.LinkType.PRODUCT and self.product:
                return self.product.get_absolute_url()
            if self.link_type == self.LinkType.PRODUCT_CATEGORY and self.product_category:
                return self.product_category.get_absolute_url()
            if self.link_type == self.LinkType.ROUTE and self.route in dict(BUILTIN_ROUTES):
                return reverse(self.route)
        except NoReverseMatch:
            return "#"
        return self.url or "#"

    @property
    def rel(self):
        parts = []
        if self.nofollow:
            parts.append("nofollow")
        if self.open_in_new_tab:
            parts += ["noopener", "noreferrer"]
        return " ".join(parts)
