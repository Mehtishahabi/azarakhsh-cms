from django.conf import settings as dj_settings
from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import can
from apps.audit.models import AuditLog, diff, log
from apps.contacts.models import FormSettings
from apps.seo.models import SEOSettings
from apps.settings_manager.models import FontFamily, FontFile, SiteSettings, SocialLink, ThemeSettings

from .. import forms as f
from ..mixins import dashboard_view

SITE_SECTIONS = {
    "general": ("تنظیمات عمومی", f.GENERAL_FIELDS, "general_settings"),
    "company": ("اطلاعات شرکت", f.COMPANY_FIELDS, "general_settings"),
    "contact": ("اطلاعات تماس", f.CONTACT_FIELDS, "general_settings"),
    "header-footer": ("هدر و فوتر", f.HEADER_FOOTER_FIELDS, "header_footer"),
    "developer": ("برند مجری", f.DEVELOPER_FIELDS, "developer_credit"),
}


def _save_singleton(request, form, obj_before, label):
    fields = list(form.fields)
    before = {k: getattr(obj_before, k + "_id", None) if hasattr(obj_before, k + "_id") else getattr(obj_before, k, None) for k in fields}
    obj = form.save()
    cache.clear()  # theme/site values feed every page
    log(request, AuditLog.Action.SETTINGS, obj, diff(before, obj, fields), repr_text=label)
    messages.success(request, f"{label} ذخیره شد.")


@dashboard_view()
def site_settings(request, section="general"):
    if section not in SITE_SECTIONS:
        section = "general"
    label, fields, perm = SITE_SECTIONS[section]
    if not can(request.user, perm):
        raise PermissionDenied
    if section == "developer" and not request.user.is_superuser:
        raise PermissionDenied  # developer branding: Super Administrator only
    obj = SiteSettings.load()
    obj = SiteSettings.objects.get(pk=obj.pk)
    form = f.site_settings_form(fields)(request.POST or None, instance=obj)
    # Header & footer also edits the social icons (header row + footer) on the same page.
    socials = f.SocialLinkFormSet(request.POST or None, queryset=SocialLink.objects.all(), prefix="social") if section == "header-footer" else None
    if request.method == "POST" and form.is_valid() and (socials is None or socials.is_valid()):
        if socials is not None:
            for s in socials.save():
                log(request, AuditLog.Action.UPDATE, s, repr_text=f"شبکه اجتماعی: {s.name}")
            for s in socials.deleted_objects:
                log(request, AuditLog.Action.DELETE, None, repr_text=f"شبکه اجتماعی: {s.name}")
        _save_singleton(request, form, SiteSettings.objects.get(pk=1), label)
        return redirect("dashboard:site_settings", section=section)
    tabs = [(k, v[0]) for k, v in SITE_SECTIONS.items() if can(request.user, v[2]) and (k != "developer" or request.user.is_superuser)]
    return render(request, "dashboard/settings/form.html", {"form": form, "socials": socials, "title": label, "tabs": tabs, "active": section})


@dashboard_view("theme")
def theme(request):
    obj = ThemeSettings.objects.get_or_create(pk=1)[0]
    preset = request.POST.get("preset")
    if preset in ThemeSettings.PRESETS:
        before = {k: getattr(obj, k) for k in ThemeSettings.PRESETS[preset]}
        obj.apply_preset(preset)
        obj.full_clean()
        obj.save()
        cache.clear()
        log(request, AuditLog.Action.SETTINGS, obj, {k: {"from": str(v), "to": str(getattr(obj, k))} for k, v in before.items()}, repr_text="اعمال قالب رنگی")
        messages.success(request, f"قالب «{ThemeSettings.PRESET_LABELS[preset]}» اعمال شد.")
        return redirect("dashboard:theme")
    form = f.ThemeForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        _save_singleton(request, form, ThemeSettings.objects.get(pk=1), "تنظیمات ظاهری")
        return redirect("dashboard:theme")
    from apps.core.themes import THEMES, resolve

    return render(request, "dashboard/settings/theme.html", {"form": form, "fonts": FontFamily.objects.prefetch_related("files"), "presets": ThemeSettings.PRESET_LABELS.items(),
                                                           "themes": THEMES.items(), "active_theme": resolve(obj.site_theme)})


@dashboard_view("fonts", "view")
def fonts(request):
    form = f.FontFamilyForm(request.POST or None)
    if request.method == "POST":
        if not can(request.user, "fonts", "create"):
            raise PermissionDenied
        if form.is_valid():
            fam = form.save(commit=False)
            fam.full_clean()
            fam.save()
            log(request, AuditLog.Action.CREATE, fam)
            messages.success(request, "فونت ایجاد شد؛ اکنون فایل‌های وزن‌های مختلف را آپلود کنید.")
            return redirect("dashboard:font_detail", pk=fam.pk)
    return render(request, "dashboard/settings/fonts.html", {"form": form, "families": FontFamily.objects.prefetch_related("files")})


@dashboard_view("fonts", "view")
def font_detail(request, pk):
    fam = get_object_or_404(FontFamily, pk=pk)
    form = f.FontFileForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if not can(request.user, "fonts", "edit"):
            raise PermissionDenied
        if form.is_valid():
            FontFile.objects.update_or_create(family=fam, weight=form.cleaned_data["weight"], style=form.cleaned_data["style"],
                                              defaults={"file": form.cleaned_data["file"], "format": form.cleaned_data["format"]})
            cache.delete("theme:fonts")
            log(request, AuditLog.Action.UPDATE, fam, {"weight": form.cleaned_data["weight"]})
            messages.success(request, "فایل فونت ذخیره شد.")
            return redirect("dashboard:font_detail", pk=fam.pk)
    return render(request, "dashboard/settings/font_detail.html", {"family": fam, "form": form})


@require_POST
@dashboard_view("fonts", "delete")
def font_file_delete(request, pk, file_pk):
    ff = get_object_or_404(FontFile, pk=file_pk, family_id=pk)
    ff.file.delete(save=False)
    ff.delete()
    cache.delete("theme:fonts")
    messages.success(request, "فایل فونت حذف شد.")
    return redirect("dashboard:font_detail", pk=pk)


@dashboard_view("seo_settings")
def seo_settings(request):
    obj = SEOSettings.objects.get_or_create(pk=1)[0]
    form = f.SEOSettingsForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        _save_singleton(request, form, SEOSettings.objects.get(pk=1), "تنظیمات سئو")
        return redirect("dashboard:seo_settings")
    return render(request, "dashboard/settings/seo.html", {"form": form})


@dashboard_view("forms")
def form_settings(request):
    obj = FormSettings.objects.get_or_create(pk=1)[0]
    form = f.FormSettingsForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        _save_singleton(request, form, FormSettings.objects.get(pk=1), "تنظیمات فرم‌ها")
        return redirect("dashboard:form_settings")
    return render(request, "dashboard/settings/form.html", {"form": form, "title": "تنظیمات فرم‌ها"})


@dashboard_view("security_settings")
def security_overview(request):
    """Shows the state of sensitive environment settings without revealing any secret."""
    s = dj_settings
    db = s.DATABASES["default"]
    checks = [
        ("حالت DEBUG", "خاموش" if not s.DEBUG else "روشن (فقط برای توسعه)", not s.DEBUG),
        ("موتور دیتابیس", db["ENGINE"].rsplit(".", 1)[-1], "postgresql" in db["ENGINE"]),
        ("Secret Key", "تنظیم شده (مقدار نمایش داده نمی‌شود)" if s.SECRET_KEY and "CHANGE_ME" not in s.SECRET_KEY else "مقدار پیش‌فرض!", "CHANGE_ME" not in s.SECRET_KEY),
        ("HTTPS Redirect", "فعال" if getattr(s, "SECURE_SSL_REDIRECT", False) else "غیرفعال", getattr(s, "SECURE_SSL_REDIRECT", False)),
        ("Secure Session Cookie", "فعال" if s.SESSION_COOKIE_SECURE else "غیرفعال", s.SESSION_COOKIE_SECURE),
        ("Secure CSRF Cookie", "فعال" if s.CSRF_COOKIE_SECURE else "غیرفعال", s.CSRF_COOKIE_SECURE),
        ("HSTS", f"{getattr(s, 'SECURE_HSTS_SECONDS', 0)} ثانیه", bool(getattr(s, "SECURE_HSTS_SECONDS", 0))),
        ("سرور ایمیل", "تنظیم شده" if s.EMAIL_HOST else "تنظیم نشده", bool(s.EMAIL_HOST)),
        ("Cache", s.CACHES["default"]["BACKEND"].rsplit(".", 1)[-1], "Redis" in s.CACHES["default"]["BACKEND"]),
        ("محدودیت ورود", f"{s.LOGIN_MAX_ATTEMPTS} تلاش / {s.LOGIN_LOCKOUT_SECONDS // 60} دقیقه", True),
        ("حداکثر حجم تصویر / ویدیو", f"{s.MAX_IMAGE_UPLOAD_SIZE // 1048576}MB / {s.MAX_VIDEO_UPLOAD_SIZE // 1048576}MB", True),
        ("نگهداری داده‌های شخصی", f"{s.PERSONAL_DATA_RETENTION_DAYS} روز", True),
    ]
    return render(request, "dashboard/settings/security.html", {"checks": checks})


# ------------------------------------------------------------------ public layout themes (preview / activate)
from django.http import Http404  # noqa: E402
from django.urls import reverse  # noqa: E402
from django.views.decorators.cache import never_cache  # noqa: E402

from apps.core.themes import THEMES, resolve  # noqa: E402

PREVIEW_TARGETS = {"home": "صفحه اصلی"}


@never_cache
@dashboard_view("theme")
def theme_preview_frame(request, key):
    if key not in THEMES:
        raise Http404
    target = request.GET.get("target") if request.GET.get("target") in PREVIEW_TARGETS else "home"
    draft = request.GET.get("draft") == "1" and can(request.user, "pages", "view")
    src = reverse("dashboard:theme_preview_render", args=[key]) + f"?target={target}" + ("&draft=1" if draft else "")
    return render(request, "dashboard/settings/theme_preview.html", {
        "key": key, "theme_def": THEMES[key], "src": src, "target": target, "draft": draft, "targets": PREVIEW_TARGETS.items(),
        "active": resolve(ThemeSettings.load().site_theme), "can_draft": can(request.user, "pages", "view"),
    })


@never_cache
@dashboard_view("theme")
def theme_preview_render(request, key):
    """Renders a public page in the requested theme for this request only; the public theme is untouched."""
    if key not in THEMES:
        raise Http404
    request.theme_preview = key
    from apps.cms.models import Page
    from apps.cms.views import render_page

    page = Page.objects.filter(kind=Page.Kind.HOME).first()
    if page is None:
        raise Http404
    if request.GET.get("draft") == "1" and can(request.user, "pages", "view"):
        from apps.cms.rendering import render_sections

        html = render_sections(page.draft_snapshot(), request, preview=True)
        response = render(request, "frontend/page.html", {"page": page, "sections_html": html, "is_preview": True, "is_home": True, "seo": None})
    else:
        response = render_page(request, page)
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Cache-Control"] = "no-store, private"
    return response


@require_POST
@dashboard_view("theme")
def theme_activate(request):
    key = request.POST.get("theme", "")
    if key not in THEMES:
        messages.error(request, "قالب انتخاب‌شده معتبر نیست.")
        return redirect("dashboard:theme")
    obj = ThemeSettings.objects.get_or_create(pk=1)[0]
    before = obj.site_theme
    if before != key:
        obj.site_theme = key
        obj.save()
        cache.clear()  # settings + menus + fragments: every public page must pick up the new layout
        log(request, AuditLog.Action.SETTINGS, obj, {"site_theme": {"from": before, "to": key}}, repr_text="تغییر قالب نمایش عمومی")
    messages.success(request, f"قالب «{THEMES[key]['label']}» فعال شد.")
    return redirect("dashboard:theme")
