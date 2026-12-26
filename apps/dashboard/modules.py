"""Concrete CRUD module definitions."""
from apps.blog.models import Article, ArticleCategory, ArticleTag
from apps.careers.models import CareerApplication, CareerPosition
from apps.cms.models import ListingHero, Page, Project
from apps.contacts.models import ContactSubmission, CooperationRequest, HandlingStatus
from apps.media_library.models import MediaFolder
from apps.navigation.models import Menu
from apps.products.models import Product, ProductCategory
from apps.seo.models import RedirectRule
from apps.settings_manager.models import SocialLink
from apps.sliders.models import Slider

from . import forms as f
from .crud import Column, Crud


class PagesCrud(Crud):
    module, model, form_class, name = "pages", Page, f.PageForm, "pages"
    title, title_singular = "صفحات", "صفحه"
    columns = [Column("عنوان", "title", link=True), Column("آدرس", "path", "code"), Column("نوع", "get_kind_display"), Column("وضعیت", "status", "status"), Column("آخرین ویرایش", "updated_at", "date")]
    search_fields = ["title", "path", "summary"]
    filters = [("kind", "نوع", Page.Kind.choices, "kind")]
    form_template = "dashboard/pages/page_form.html"
    form_tabs = [
        ("اطلاعات صفحه", ["title", "slug", "parent", "kind", "summary", "show_breadcrumb", "show_title", "publish_at"]),
        ("سربرگ صفحه", ["hero_style", "hero_media", "hero_mobile_media", "hero_height"]),
        ("سئو", ["seo_title", "meta_description", "meta_robots", "canonical_url", "og_title", "og_description", "og_image", "twitter_card", "focus_keyword", "include_in_sitemap"]),
    ]

    def before_save(self, request, obj, form, created):
        super().before_save(request, obj, form, created)
        obj._old_path = None if created else Page.objects.filter(pk=obj.pk).values_list("path", flat=True).first()

    def after_save(self, request, obj, form, created):
        from apps.cms.models import PageRevision

        if obj._old_path and obj._old_path != obj.path and obj.published_at:
            from django.contrib import messages

            messages.warning(request, "آدرس صفحه منتشرشده تغییر کرد. پیشنهاد ساخت ریدایرکت ۳۰۱ از آدرس قبلی در بالای فرم نمایش داده شده است.")
            request.session["redirect_suggestion"] = {"old": obj._old_path, "new": obj.path}
        PageRevision.capture(obj, request.user, note="ایجاد" if created else "ویرایش تنظیمات صفحه")

    def perform_delete(self, request, obj):
        from django.core.exceptions import ValidationError

        if obj.system_key or obj.kind == Page.Kind.HOME:
            raise ValidationError("صفحات سیستمی قابل حذف نیستند؛ می‌توانید آن‌ها را از انتشار خارج کنید.")
        if obj.children.exists():
            raise ValidationError("ابتدا زیرصفحه‌ها را حذف یا جابه‌جا کنید.")
        obj.delete()


class ListingHeroCrud(Crud):
    module, model, form_class, name = "pages", ListingHero, f.ListingHeroForm, "listing_heroes"
    title, title_singular = "سربرگ صفحات فهرست", "سربرگ"
    columns = [Column("صفحه", "get_key_display", link=True), Column("سبک", "get_hero_style_display"), Column("رسانه", "hero_media")]
    allow_create = False

    def get_queryset(self, request):
        # One fixed row per listing route: rows always exist, so there is nothing to create or delete.
        existing = set(ListingHero.objects.values_list("key", flat=True))
        ListingHero.objects.bulk_create([ListingHero(key=k) for k, _ in ListingHero.KEYS if k not in existing])
        return super().get_queryset(request)

    def perform_delete(self, request, obj):
        from django.core.exceptions import ValidationError

        raise ValidationError("این سربرگ‌ها ثابت هستند؛ برای بازگشت به حالت عادی، سبک را «پیش‌فرض» کنید.")


class ProjectsCrud(Crud):
    module, model, form_class, name = "projects", Project, f.ProjectForm, "projects"
    title, title_singular = "پروژه‌ها", "پروژه"
    columns = [Column("عنوان", "title", link=True), Column("محل", "location"), Column("وضعیت", "status", "status"), Column("ترتیب", "order")]
    search_fields = ["title", "summary"]


class SlidersCrud(Crud):
    module, model, form_class, name = "sliders", Slider, f.SliderForm, "sliders"
    title, title_singular = "اسلایدرها", "اسلایدر"
    columns = [Column("عنوان", "title", link=True), Column("نوع نمایش", "get_display_display"), Column("تعداد اسلاید", "slides.count"), Column("فعال", "is_active", "bool")]
    search_fields = ["title"]
    form_template = "dashboard/sliders/slider_form.html"


class MediaFoldersCrud(Crud):
    module, model, form_class, name = "media_folders", MediaFolder, f.MediaFolderForm, "media_folders"
    title, title_singular = "دسته‌بندی رسانه‌ها", "دسته‌بندی"
    columns = [Column("نام", "name", link=True), Column("والد", "parent"), Column("تعداد فایل", "assets.count")]
    search_fields = ["name"]


class ProductCategoriesCrud(Crud):
    module, model, form_class, name = "product_categories", ProductCategory, f.ProductCategoryForm, "product_categories"
    title, title_singular = "دسته‌بندی محصولات", "دسته‌بندی"
    columns = [Column("نام", "name", link=True), Column("Slug", "slug", "code"), Column("والد", "parent"), Column("فعال", "is_active", "bool"), Column("ترتیب", "order")]
    search_fields = ["name", "slug"]


class ProductsCrud(Crud):
    module, model, form_class, name = "products", Product, f.ProductForm, "products"
    title, title_singular = "محصولات", "محصول"
    columns = [Column("", "main_image", "thumb"), Column("نام", "name", link=True), Column("دسته‌بندی", "category"), Column("ویژه", "is_featured", "bool"), Column("وضعیت", "status", "status"), Column("ترتیب", "order")]
    search_fields = ["name", "short_description"]
    select_related = ["category", "main_image"]
    filters = [("category", "دسته‌بندی", [], "category_id")]
    form_template = "dashboard/products/product_form.html"

    def extra_context(self, request, obj=None):
        if not obj:
            return {}
        from apps.cms.sections import ICON_CHOICES

        gallery = [{"id": g.media_id, "kind": g.media.kind, "title": g.media.title, "thumb": g.media.thumb_url} for g in obj.gallery.select_related("media")]
        return {"children_json": {"specs": list(obj.specifications.values("name", "value", "unit")), "features": list(obj.features.values("title", "icon")), "gallery": gallery},
                "icon_choices": ICON_CHOICES}
    export_fields = ["name", "slug", "category", "status", "is_featured", "short_description"]
    form_tabs = [
        ("اطلاعات اصلی", ["name", "slug", "category", "short_description", "is_featured", "order", "publish_at"]),
        ("توضیحات", ["description", "applications", "benefits"]),
        ("رسانه و فایل", ["main_image", "video", "catalog"]),
        ("ارتباطات و CTA", ["related_products", "cta_consultation", "cta_catalog"]),
        ("سئو", ["seo_title", "meta_description", "meta_robots", "canonical_url", "og_title", "og_description", "og_image", "twitter_card", "focus_keyword", "include_in_sitemap"]),
    ]

    def get_filters(self):
        filters = super().get_filters()
        cats = [(c.pk, c.name) for c in ProductCategory.objects.all()]
        return [(p, lbl, cats if p == "category" else ch, lk) for p, lbl, ch, lk in filters]


class ArticleCategoriesCrud(Crud):
    module, model, form_class, name = "article_categories", ArticleCategory, f.ArticleCategoryForm, "article_categories"
    title, title_singular = "دسته‌بندی مقالات", "دسته‌بندی"
    columns = [Column("نام", "name", link=True), Column("Slug", "slug", "code"), Column("تعداد مقاله", "articles.count")]
    search_fields = ["name"]


class ArticleTagsCrud(Crud):
    module, model, form_class, name = "article_tags", ArticleTag, f.ArticleTagForm, "article_tags"
    title, title_singular = "برچسب‌ها", "برچسب"
    columns = [Column("نام", "name", link=True), Column("Slug", "slug", "code")]
    search_fields = ["name"]


class ArticlesCrud(Crud):
    module, model, form_class, name = "articles", Article, f.ArticleForm, "articles"
    title, title_singular = "مقالات و اخبار", "مقاله"
    columns = [Column("", "featured_image", "thumb"), Column("عنوان", "title", link=True), Column("نوع", "get_kind_display"), Column("دسته‌بندی", "category"), Column("نویسنده", "author"), Column("وضعیت", "status", "status"), Column("تاریخ", "display_date", "date")]
    search_fields = ["title", "excerpt", "body"]
    select_related = ["category", "author", "featured_image"]
    filters = [("kind", "نوع", Article.Kind.choices, "kind")]
    export_fields = ["title", "slug", "kind", "category", "author", "status", "published_at"]
    form_tabs = [
        ("محتوا", ["title", "slug", "kind", "excerpt", "body"]),
        ("انتشار و دسته‌بندی", ["featured_image", "category", "tags", "author", "is_featured", "show_toc", "order", "publish_at", "related_articles"]),
        ("سئو", ["seo_title", "meta_description", "meta_robots", "canonical_url", "og_title", "og_description", "og_image", "twitter_card", "focus_keyword", "include_in_sitemap"]),
    ]

    def before_save(self, request, obj, form, created):
        super().before_save(request, obj, form, created)
        if created and not obj.author_id:
            obj.author = request.user


class CareersCrud(Crud):
    module, model, form_class, name = "careers", CareerPosition, f.CareerPositionForm, "careers"
    title, title_singular = "فرصت‌های شغلی", "فرصت شغلی"
    columns = [Column("عنوان", "title", link=True), Column("واحد", "department"), Column("پذیرش", "is_open", "bool"), Column("وضعیت", "status", "status"), Column("درخواست‌ها", "applications.count")]
    search_fields = ["title", "department"]


class SubmissionCrud(Crud):
    allow_create = False
    form_template = "dashboard/submissions/detail.html"
    filters = [("handling_status", "وضعیت رسیدگی", HandlingStatus.choices, "handling_status"), ("is_read", "خوانده‌شده", [("True", "بله"), ("False", "خیر")], "is_read")]

    def form_view(self, request, pk=None):
        from django.http import Http404

        if pk is None:
            raise Http404
        obj = self.model.objects.filter(pk=pk).first()
        if obj and not obj.is_read:
            obj.is_read = True
            obj.save(update_fields=["is_read"])
        return super().form_view(request, pk)

    def tracked_fields(self, form):
        return ["handling_status", "internal_note", "assigned_to"]


class ContactsCrud(SubmissionCrud):
    module, model, form_class, name = "contacts", ContactSubmission, f.SubmissionHandleForm, "contacts"
    title, title_singular = "پیام‌های تماس", "پیام"
    columns = [Column("نام", "full_name", link=True), Column("موضوع", "subject"), Column("نوع", "get_request_type_display"), Column("خوانده‌شده", "is_read", "bool"), Column("رسیدگی", "get_handling_status_display"), Column("تاریخ", "created_at", "datetime")]
    search_fields = ["full_name", "phone", "email", "subject", "message"]
    export_fields = ["full_name", "phone", "email", "subject", "message", "request_type", "handling_status", "created_at"]


class CooperationCrud(SubmissionCrud):
    module, model, form_class, name = "cooperation", CooperationRequest, f.CooperationHandleForm, "cooperation"
    title, title_singular = "درخواست‌های همکاری", "درخواست"
    columns = [Column("نام", "full_name", link=True), Column("شرکت", "company_name"), Column("نوع", "get_cooperation_type_display"), Column("خوانده‌شده", "is_read", "bool"), Column("رسیدگی", "get_handling_status_display"), Column("تاریخ", "created_at", "datetime")]
    search_fields = ["full_name", "company_name", "phone", "email", "message"]
    export_fields = ["cooperation_type", "company_name", "full_name", "phone", "email", "city", "message", "handling_status", "created_at"]


class ApplicationsCrud(SubmissionCrud):
    module, model, form_class, name = "applications", CareerApplication, f.ApplicationHandleForm, "applications"
    title, title_singular = "درخواست‌های استخدام", "درخواست"
    columns = [Column("نام", "full_name", link=True), Column("موقعیت", "position"), Column("خوانده‌شده", "is_read", "bool"), Column("رسیدگی", "get_handling_status_display"), Column("تاریخ", "created_at", "datetime")]
    search_fields = ["full_name", "email", "phone"]
    select_related = ["position"]
    export_fields = ["full_name", "phone", "email", "position", "handling_status", "created_at"]


class MenusCrud(Crud):
    module, model, form_class, name = "menus", Menu, f.MenuForm, "menus"
    title, title_singular = "منوها", "منو"
    columns = [Column("نام", "name", link=True), Column("محل", "get_location_display"), Column("تعداد آیتم", "items.count"), Column("فعال", "is_active", "bool")]
    form_template = "dashboard/menus/menu_form.html"

    def extra_context(self, request, obj=None):
        if not obj:
            return {}
        items = list(obj.items.select_related("page", "article", "product", "product_category").order_by("order", "id"))
        by_id = {i.pk: i for i in items}
        children = {}
        for i in items:
            children.setdefault(i.parent_id, []).append(i)
        ordered = []

        def walk(parent, depth):
            for i in children.get(parent, []):
                i.depth = min(depth, 2)
                ordered.append(i)
                walk(i.pk, depth + 1)

        walk(None, 0)
        ordered += [i for i in items if i not in ordered and i.parent_id not in by_id]
        return {"items": ordered}


class RedirectsCrud(Crud):
    module, model, form_class, name = "redirects", RedirectRule, f.RedirectForm, "redirects"

    def get_form_kwargs(self, request, obj):
        if obj is None and request.method == "GET":
            return {"initial": {k: request.GET[k][:500] for k in ("old_path", "new_url") if k in request.GET}}
        return {}

    def after_save(self, request, obj, form, created):
        request.session.pop("redirect_suggestion", None)
    title, title_singular = "ریدایرکت‌ها", "ریدایرکت"
    columns = [Column("آدرس قدیمی", "old_path", "code", link=True), Column("آدرس جدید", "new_url", "code"), Column("نوع", "redirect_type"), Column("فعال", "is_active", "bool"), Column("استفاده", "hits")]
    search_fields = ["old_path", "new_url"]


class SocialCrud(Crud):
    module, model, form_class, name = "social", SocialLink, f.SocialLinkForm, "social"
    title, title_singular = "شبکه‌های اجتماعی", "شبکه اجتماعی"
    columns = [Column("نام", "name", link=True), Column("آیکون", "get_icon_display"), Column("آدرس", "url", "code"), Column("نمایش", "is_active", "bool"), Column("ترتیب", "order")]


CRUDS = [PagesCrud(), ProjectsCrud(), SlidersCrud(), MediaFoldersCrud(), ProductCategoriesCrud(), ProductsCrud(), ArticleCategoriesCrud(),
         ArticleTagsCrud(), ArticlesCrud(), CareersCrud(), ContactsCrud(), CooperationCrud(), ApplicationsCrud(), MenusCrud(), RedirectsCrud(), SocialCrud(), ListingHeroCrud()]
CRUD_BY_NAME = {c.name: c for c in CRUDS}
