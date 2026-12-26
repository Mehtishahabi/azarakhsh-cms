import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.password_validation import validate_password
from django.db.models import ForeignKey, ManyToManyField

from apps.accounts.permissions import MODULES, SETTINGS_PERMS, module_actions, perm_for
from apps.blog.models import Article, ArticleCategory, ArticleTag
from apps.careers.models import CareerApplication, CareerPosition
from apps.cms.models import ListingHero, Page, PageSection, Project
from apps.contacts.models import ContactSubmission, CooperationRequest, FormSettings
from apps.core.models import HeroFieldsMixin, SeoFieldsMixin, unique_slugify
from apps.media_library.models import MediaAsset, MediaFolder
from apps.navigation.models import Menu, MenuItem
from apps.products.models import Product, ProductCategory
from apps.seo.models import RedirectRule, SEOSettings
from apps.settings_manager.models import FontFamily, SiteSettings, SocialLink, ThemeSettings
from apps.sliders.models import Slide, Slider

from .widgets import ColorWidget, DateTimeLocalWidget, MediaPickerWidget, RichTextWidget

User = get_user_model()


def media_kind(field):
    lc = field.remote_field.limit_choices_to or {}
    return lc.get("kind", "media")


class StyledFormMixin:
    """Applies dashboard CSS classes and media pickers to every field automatically."""

    richtext_fields = ()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        model = getattr(getattr(self, "_meta", None), "model", None)
        for name, field in self.fields.items():
            model_field = None
            if model:
                try:
                    model_field = model._meta.get_field(name)
                except Exception:
                    model_field = None
            if model_field is not None and model_field.is_relation and model_field.related_model is MediaAsset:
                multiple = isinstance(model_field, ManyToManyField)
                field.widget = MediaPickerWidget(kind=media_kind(model_field), multiple=multiple)
            elif name in self.richtext_fields:
                field.widget = RichTextWidget()
            elif isinstance(field, forms.DateTimeField):
                field.widget = DateTimeLocalWidget()
                field.input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
            w = field.widget
            if isinstance(w, (forms.CheckboxInput,)):
                w.attrs.setdefault("class", "switch")
            elif isinstance(w, forms.CheckboxSelectMultiple):
                pass
            elif not isinstance(w, MediaPickerWidget):
                w.attrs.setdefault("class", "input")
            if isinstance(w, forms.Textarea) and not isinstance(w, RichTextWidget):
                w.attrs.setdefault("rows", 4)
            if getattr(field, "max_length", None) and name in ("seo_title", "meta_description", "og_title", "og_description"):
                w.attrs["data-counter"] = field.max_length


class SlugAutoMixin:
    slug_source = "title"

    def clean_slug(self):
        slug = self.cleaned_data.get("slug")
        if not slug:
            source = self.data.get(self.slug_source) or ""
            slug = unique_slugify(self.instance, source)
        return slug


SEO_FIELDS = SeoFieldsMixin.SEO_FIELDS
HERO_FIELDS = HeroFieldsMixin.HERO_FIELDS


class PageForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Page
        fields = ["title", "slug", "parent", "kind", "summary", "show_breadcrumb", "show_title", "publish_at"] + HERO_FIELDS + SEO_FIELDS

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        if self.instance.pk:
            self.fields["parent"].queryset = Page.objects.exclude(pk=self.instance.pk)
        if self.instance.system_key:
            self.fields["slug"].disabled = True
            self.fields["kind"].disabled = True

    def clean_slug(self):
        slug = self.cleaned_data.get("slug")
        if not slug and self.cleaned_data.get("kind") != Page.Kind.HOME:
            slug = unique_slugify(self.instance, self.data.get("title", ""))
        return slug


class SectionMetaForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = PageSection
        fields = ["admin_name", "is_active"] + PageSection.STYLE_FIELDS

    def __init__(self, *a, allow_css=False, **k):
        super().__init__(*a, **k)
        css = self.fields["custom_css"]
        css.widget.attrs.update({"dir": "ltr", "rows": 8, "spellcheck": "false", "style": "font-family: ui-monospace, Consolas, monospace"})
        if not allow_css:
            css.disabled = True  # keeps the stored value; requires cms.custom_code_page to change
            css.help_text = "ویرایش CSS سفارشی نیاز به مجوز «کد سفارشی» دارد."


class ListingHeroForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ListingHero
        fields = ["key", "title", "subtitle"] + HERO_FIELDS

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["key"].disabled = True


class ProjectForm(SlugAutoMixin, StyledFormMixin, forms.ModelForm):
    richtext_fields = ("body",)

    class Meta:
        model = Project
        fields = ["title", "slug", "summary", "body", "cover", "gallery", "location", "year", "order", "publish_at"] + SEO_FIELDS

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["slug"].required = False


class SliderForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Slider
        exclude = ["created_by", "updated_by"]


class SlideForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Slide
        exclude = ["slider", "order"]

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["media"].widget = MediaPickerWidget(kind="media")
        self.fields["mobile_media"].widget = MediaPickerWidget(kind="media")
        self.fields["media"].required = True


class MediaUploadForm(forms.Form):
    files = forms.FileField(label="فایل‌ها", widget=forms.ClearableFileInput(attrs={"class": "input"}))
    folder = forms.ModelChoiceField(MediaFolder.objects.all(), required=False, label="دسته‌بندی", widget=forms.Select(attrs={"class": "input"}))


class MediaEditForm(StyledFormMixin, forms.ModelForm):
    replace_file = forms.FileField(label="جایگزینی فایل (همان نوع)", required=False)

    class Meta:
        model = MediaAsset
        fields = ["title", "alt_text", "caption", "description", "folder", "poster"]


class MediaFolderForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = MediaFolder
        fields = ["name", "parent"]


class ProductCategoryForm(SlugAutoMixin, StyledFormMixin, forms.ModelForm):
    slug_source = "name"

    class Meta:
        model = ProductCategory
        fields = ["name", "slug", "parent", "description", "image", "video", "is_active", "order"] + HERO_FIELDS + SEO_FIELDS

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["slug"].required = False


class ProductForm(SlugAutoMixin, StyledFormMixin, forms.ModelForm):
    slug_source = "name"
    richtext_fields = ("description", "applications", "benefits")

    class Meta:
        model = Product
        fields = ["name", "slug", "category", "short_description", "description", "applications", "benefits", "main_image", "video", "catalog",
                  "related_products", "is_featured", "order", "cta_consultation", "cta_catalog", "publish_at"] + SEO_FIELDS
        widgets = {"related_products": forms.SelectMultiple(attrs={"size": 6})}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["slug"].required = False
        if self.instance.pk:
            self.fields["related_products"].queryset = Product.objects.exclude(pk=self.instance.pk)


class ArticleCategoryForm(SlugAutoMixin, StyledFormMixin, forms.ModelForm):
    slug_source = "name"

    class Meta:
        model = ArticleCategory
        fields = ["name", "slug", "description", "order"] + HERO_FIELDS + SEO_FIELDS

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["slug"].required = False


class ArticleTagForm(SlugAutoMixin, StyledFormMixin, forms.ModelForm):
    slug_source = "name"

    class Meta:
        model = ArticleTag
        fields = ["name", "slug"]

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["slug"].required = False


class ArticleForm(SlugAutoMixin, StyledFormMixin, forms.ModelForm):
    richtext_fields = ("body",)

    class Meta:
        model = Article
        fields = ["title", "slug", "kind", "excerpt", "body", "featured_image", "category", "tags", "author", "related_articles",
                  "is_featured", "show_toc", "order", "publish_at"] + SEO_FIELDS
        widgets = {"tags": forms.CheckboxSelectMultiple, "related_articles": forms.SelectMultiple(attrs={"size": 6})}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["slug"].required = False
        self.fields["author"].queryset = User.objects.filter(is_staff=True)
        if self.instance.pk:
            self.fields["related_articles"].queryset = Article.objects.exclude(pk=self.instance.pk)


class CareerPositionForm(SlugAutoMixin, StyledFormMixin, forms.ModelForm):
    richtext_fields = ("description", "requirements")

    class Meta:
        model = CareerPosition
        fields = ["title", "slug", "department", "location", "employment_type", "summary", "description", "requirements", "is_open", "deadline", "publish_at"] + SEO_FIELDS
        widgets = {"deadline": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["slug"].required = False


class SubmissionHandleForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ContactSubmission
        fields = ["handling_status", "assigned_to", "internal_note"]

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["assigned_to"].queryset = User.objects.filter(is_staff=True, is_active=True)


class CooperationHandleForm(SubmissionHandleForm):
    class Meta(SubmissionHandleForm.Meta):
        model = CooperationRequest


class ApplicationHandleForm(SubmissionHandleForm):
    class Meta(SubmissionHandleForm.Meta):
        model = CareerApplication


class FormSettingsForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = FormSettings
        fields = "__all__"


class MenuForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Menu
        fields = ["name", "location", "is_active"]


class MenuItemForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = MenuItem
        fields = ["title", "parent", "link_type", "page", "article", "product", "product_category", "route", "url", "open_in_new_tab", "nofollow", "is_active"]

    def __init__(self, *a, menu=None, **k):
        super().__init__(*a, **k)
        menu = menu or self.instance.menu
        qs = MenuItem.objects.filter(menu=menu)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        self.fields["parent"].queryset = qs
        self.instance.menu = menu


class RedirectForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = RedirectRule
        fields = ["old_path", "new_url", "redirect_type", "is_active"]


class SEOSettingsForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = SEOSettings
        fields = "__all__"


GENERAL_FIELDS = ["site_name_fa", "site_name_en", "tagline", "logo", "logo_light", "logo_dark", "favicon", "domain", "default_language", "timezone",
                  "maintenance_mode", "maintenance_message", "enable_blog", "enable_projects", "enable_careers"]
COMPANY_FIELDS = ["legal_name", "about", "history", "mission", "vision", "values"]
CONTACT_FIELDS = ["phone", "mobile", "email", "office_address", "factory_address", "map_latitude", "map_longitude", "working_hours", "whatsapp", "notification_emails"]
HEADER_FOOTER_FIELDS = ["header_cta_text", "header_cta_url", "sticky_header", "transparent_header_on_home", "show_search_in_header",
                        "header_show_social", "footer_about", "footer_logo", "copyright_text", "copyright_link_text", "copyright_link_url", "footer_show_contact", "footer_show_social", "footer_show_menu"]
DEVELOPER_FIELDS = ["developer_credit_text", "developer_credit_url", "show_developer_credit"]


def site_settings_form(fields_):
    class _Form(StyledFormMixin, forms.ModelForm):
        class Meta:
            model = SiteSettings
            fields = fields_

        def clean_header_cta_url(self):
            from apps.core.validators import validate_link

            v = self.cleaned_data.get("header_cta_url", "")
            validate_link(v)
            return v

        def clean_copyright_link_url(self):
            from apps.core.validators import validate_link

            v = self.cleaned_data.get("copyright_link_url", "")
            validate_link(v)
            return v

        def clean(self):
            data = super().clean()
            phrase = (data.get("copyright_link_text") or "").strip()
            if "copyright_text" in data and phrase and phrase not in (data.get("copyright_text") or ""):
                self.add_error("copyright_link_text", "این عبارت باید دقیقاً در متن کپی‌رایت وجود داشته باشد.")
            return data

        def clean_notification_emails(self):
            from django.core.validators import validate_email

            v = self.cleaned_data.get("notification_emails", "")
            for e in [x.strip() for x in v.split(",") if x.strip()]:
                try:
                    validate_email(e)
                except forms.ValidationError:
                    raise forms.ValidationError(f"ایمیل نامعتبر: {e}")
            return v

    return _Form


class ThemeForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ThemeSettings
        fields = "__all__"
        widgets = {f: ColorWidget for f in ["color_primary", "color_primary_dark", "color_secondary", "color_background", "color_surface", "color_muted", "color_text"]}

    def clean(self):
        data = super().clean()
        for k, v in list(data.items()):
            if k.startswith("color_") and isinstance(v, str):
                data[k] = v.upper()
        return data


class SocialLinkForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = SocialLink
        fields = ["name", "icon", "custom_icon", "url", "is_active", "show_in_header", "order"]
        widgets = {"url": forms.URLInput(attrs={"dir": "ltr", "placeholder": "https://"})}


SocialLinkFormSet = forms.modelformset_factory(SocialLink, form=SocialLinkForm, extra=1, can_delete=True)


class FontFamilyForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = FontFamily
        fields = ["name", "fallback"]


class FontFileForm(forms.Form):
    weight = forms.TypedChoiceField(label="وزن", choices=[(w, str(w)) for w in range(100, 1000, 100)], coerce=int, initial=400, widget=forms.Select(attrs={"class": "input"}))
    style = forms.ChoiceField(label="استایل", choices=[("normal", "normal"), ("italic", "italic")], widget=forms.Select(attrs={"class": "input"}))
    file = forms.FileField(label="فایل (woff2, woff, ttf, otf)", widget=forms.ClearableFileInput(attrs={"class": "input", "accept": ".woff2,.woff,.ttf,.otf"}))

    def clean_file(self):
        from apps.settings_manager.models import FontFile

        f = self.cleaned_data["file"]
        if f.size > 5 * 1024 * 1024:
            raise forms.ValidationError("حداکثر حجم فایل فونت ۵ مگابایت است.")
        fmt = FontFile.detect_format(f)
        if not fmt:
            raise forms.ValidationError("فایل فونت معتبر نیست.")
        self.cleaned_data["format"] = fmt
        return f


# ------------------------------------------------------------------ users & roles


class UserForm(StyledFormMixin, forms.ModelForm):
    password1 = forms.CharField(label="رمز عبور", required=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="تکرار رمز عبور", required=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    groups = forms.ModelMultipleChoiceField(Group.objects.filter(role__isnull=False).order_by("id"), required=False, label="نقش‌ها", widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "phone", "job_title", "is_active", "groups"]

    def __init__(self, *a, request_user=None, **k):
        super().__init__(*a, **k)
        self.request_user = request_user
        if not self.instance.pk:
            self.fields["password1"].required = True
            self.fields["password2"].required = True
        if request_user and not request_user.is_superuser:
            # Non-superusers can't grant the Super Administrator role (privilege escalation).
            self.fields["groups"].queryset = self.fields["groups"].queryset.exclude(name="Super Administrator")

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 or p2:
            if p1 != p2:
                self.add_error("password2", "رمزهای عبور یکسان نیستند.")
            else:
                try:
                    validate_password(p1, self.instance)
                except forms.ValidationError as e:
                    self.add_error("password1", e)
        if self.instance.pk and self.request_user and self.instance.pk == self.request_user.pk and not data.get("is_active"):
            self.add_error("is_active", "نمی‌توانید حساب خودتان را غیرفعال کنید.")
        if self.instance.is_superuser and self.request_user and not self.request_user.is_superuser:
            raise forms.ValidationError("ویرایش مدیر کل فقط توسط مدیر کل مجاز است.")
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get("password1"):
            user.set_password(self.cleaned_data["password1"])
        user.is_staff = True
        if commit:
            user.save()
            groups = list(self.cleaned_data["groups"])
            if self.request_user and not self.request_user.is_superuser:
                keep = user.groups.filter(name="Super Administrator")
                groups += list(keep)
            user.groups.set(groups)
        return user


ACTION_LABELS = {"view": "مشاهده", "create": "ایجاد", "edit": "ویرایش", "delete": "حذف", "publish": "انتشار", "unpublish": "لغو انتشار", "approve": "تأیید", "export": "خروجی"}
SETTINGS_LABELS = {
    "general_settings": "تنظیمات عمومی و اطلاعات شرکت", "header_footer": "هدر و فوتر", "theme": "ظاهر سایت (رنگ و فونت)",
    "security_settings": "مشاهده تنظیمات امنیت و محیط", "developer_credit": "برند مجری (فقط مدیر کل)", "seo_settings": "تنظیمات سئو",
    "forms": "تنظیمات فرم‌ها", "roles": "مدیریت نقش‌ها و مجوزها", "security_reports": "گزارش‌های امنیتی", "media_settings": "تنظیمات فایل‌ها",
    "resume": "دانلود رزومه‌ها",
}


def permission_matrix():
    rows = []
    for key, (label, *_rest) in MODULES.items():
        available = set(module_actions(key))
        cells = [(f"{key}:{a}", ACTION_LABELS[a]) if a in available else None for a in ACTION_LABELS]
        rows.append({"key": key, "label": label, "cells": cells})
    return rows


class RoleForm(forms.Form):
    title = forms.CharField(label="عنوان نقش", max_length=100, widget=forms.TextInput(attrs={"class": "input"}))
    description = forms.CharField(label="توضیحات", required=False, widget=forms.Textarea(attrs={"class": "input", "rows": 2}))

    def __init__(self, *a, role=None, request_user=None, **k):
        super().__init__(*a, **k)
        self.role, self.request_user = role, request_user
        if role:
            self.initial.update({"title": role.title, "description": role.description})
            current = set(role.group.permissions.values_list("content_type__app_label", "codename"))
            self.selected = {key for key in self.all_keys() if tuple(self.perm_of(key).split(".")) in current}
        else:
            self.selected = set()

    @staticmethod
    def perm_of(key):
        if key.startswith("settings:"):
            return SETTINGS_PERMS[key.split(":", 1)[1]]
        module, action = key.split(":")
        return perm_for(module, action)

    @staticmethod
    def all_keys():
        keys = [f"{m}:{a}" for m in MODULES for a in module_actions(m)]
        return keys + [f"settings:{k}" for k in SETTINGS_PERMS]

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        qs = Group.objects.filter(name=title)
        if self.role:
            qs = qs.exclude(pk=self.role.group_id)
        if qs.exists():
            raise forms.ValidationError("نقشی با این عنوان وجود دارد.")
        return title

    def chosen_permissions(self):
        keys = [k for k in self.data.getlist("perms") if k in set(self.all_keys())]
        if not self.request_user.is_superuser:
            # A manager can only grant permissions they themselves hold.
            keys = [k for k in keys if self.request_user.has_perm(self.perm_of(k))]
        perms = []
        for k in keys:
            app, codename = self.perm_of(k).split(".")
            p = Permission.objects.filter(content_type__app_label=app, codename=codename).first()
            if p:
                perms.append(p)
        return perms


class ProfileForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone"]


def is_safe_font_name(value):
    return bool(re.fullmatch(r"[A-Za-z0-9 \-]{2,80}", value or ""))
