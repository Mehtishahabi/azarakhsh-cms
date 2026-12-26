"""Page Builder: add / edit / reorder / duplicate / toggle / delete sections, preview, revisions."""
import json

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F, Max
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.accounts.permissions import can
from apps.audit.models import AuditLog, log
from apps.cms.models import Page, PageRevision, PageSection
from apps.cms.rendering import render_sections
from apps.cms.sections import CUSTOM_CODE_TYPES, REGISTRY, get_section_type, grouped_types, schema_as_json
from apps.media_library.models import MediaAsset

from ..forms import SectionMetaForm
from ..mixins import dashboard_view


def _page(pk):
    return get_object_or_404(Page, pk=pk)


def _media_preview_map(data, section_type):
    ids = section_type.media_ids(data)
    return {a.pk: {"id": a.pk, "title": a.title, "kind": a.kind, "thumb": a.thumb_url, "url": a.url} for a in MediaAsset.objects.filter(pk__in=ids)}


def _guard_custom_code(request, section_type_key):
    if section_type_key in CUSTOM_CODE_TYPES and not can(request.user, "custom_code"):
        raise PermissionDenied


def _ref_options():
    from apps.blog.models import ArticleCategory
    from apps.products.models import ProductCategory
    from apps.settings_manager.models import FontFamily
    from apps.sliders.models import Slider

    return {
        "slider": [(s.pk, s.title) for s in Slider.objects.all()],
        "product_category": [(c.pk, c.name) for c in ProductCategory.objects.all()],
        "article_category": [(c.pk, c.name) for c in ArticleCategory.objects.all()],
        "font": [(f.pk, f.name) for f in FontFamily.objects.order_by("name")],
    }


@dashboard_view("pages", "view")
def builder(request, pk):
    page = _page(pk)
    sections = page.section_rows()
    return render(request, "dashboard/pages/builder.html", {
        "page": page, "sections": sections, "groups": grouped_types(can(request.user, "custom_code")),
        "can_edit": can(request.user, "pages", "edit"),
        "revisions": page.revisions.select_related("created_by")[:20],
    })


@require_POST
@dashboard_view("pages", "edit")
def section_add(request, pk):
    page = _page(pk)
    st = get_section_type(request.POST.get("section_type", ""))
    _guard_custom_code(request, st.key)
    order = (page.sections.aggregate(m=Max("order"))["m"] or 0) + 1
    section = PageSection.objects.create(page=page, section_type=st.key, admin_name=st.label, data=st.initial(), order=order, is_active=False,
                                         created_by=request.user, updated_by=request.user)
    log(request, AuditLog.Action.CREATE, section)
    messages.info(request, "بخش اضافه شد و تا تکمیل محتوا غیرفعال است.")
    return redirect("dashboard:section_edit", pk=page.pk, sid=section.pk)


@dashboard_view("pages", "view")
def section_edit(request, pk, sid):
    page = _page(pk)
    section = get_object_or_404(PageSection, pk=sid, page=page)  # IDOR guard: section must belong to page
    st = section.type_def
    errors, data = {}, section.data
    meta_form = SectionMetaForm(request.POST or None, instance=section, allow_css=can(request.user, "custom_code"))
    if request.method == "POST":
        if not can(request.user, "pages", "edit"):
            raise PermissionDenied
        _guard_custom_code(request, section.section_type)
        try:
            raw = json.loads(request.POST.get("data") or "{}")
        except json.JSONDecodeError:
            raw = {}
        data = raw
        try:
            cleaned = st.clean(raw)
        except ValidationError as e:
            errors = e.message_dict
            cleaned = None
        if meta_form.is_valid() and cleaned is not None:
            section = meta_form.save(commit=False)
            section.data = cleaned
            section.updated_by = request.user
            section.save()
            log(request, AuditLog.Action.UPDATE, section)
            messages.success(request, "بخش ذخیره شد. برای نمایش عمومی، صفحه را منتشر کنید.")
            if "save_close" in request.POST:
                return redirect("dashboard:page_builder", pk=page.pk)
            return redirect("dashboard:section_edit", pk=page.pk, sid=section.pk)
        messages.error(request, "لطفاً خطاهای فرم را برطرف کنید.")
    return render(request, "dashboard/pages/section_edit.html", {
        "page": page, "section": section, "type": st, "meta_form": meta_form,
        "schema_json": schema_as_json(st), "data_json": data, "errors_json": errors,
        "media_json": _media_preview_map(data if isinstance(data, dict) else {}, st), "refs_json": _ref_options(),
        "can_edit": can(request.user, "pages", "edit") and (st.key not in CUSTOM_CODE_TYPES or can(request.user, "custom_code")),
    })


@require_POST
@dashboard_view("pages", "edit")
def section_reorder(request, pk):
    page = _page(pk)
    try:
        ids = [int(i) for i in json.loads(request.body or "[]")]
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"ok": False, "error": "داده نامعتبر"}, status=400)
    owned = set(page.sections.values_list("pk", flat=True))
    if set(ids) != owned:
        return JsonResponse({"ok": False, "error": "فهرست بخش‌ها با صفحه مطابقت ندارد."}, status=400)
    with transaction.atomic():
        for i, sid in enumerate(ids):
            PageSection.objects.filter(pk=sid, page=page).update(order=i + 1)
        Page.objects.filter(pk=page.pk).update(has_unpublished_changes=True)
    log(request, AuditLog.Action.UPDATE, page, {"sections_order": ids})
    return JsonResponse({"ok": True})


@require_POST
@dashboard_view("pages", "edit")
def section_action(request, pk, sid, action):
    page = _page(pk)
    section = get_object_or_404(PageSection, pk=sid, page=page)
    if action == "duplicate":
        _guard_custom_code(request, section.section_type)
        PageSection.objects.filter(page=page, order__gt=section.order).update(order=F("order") + 1)
        clone = PageSection.objects.get(pk=section.pk)
        clone.pk = None
        clone.admin_name = f"{section.admin_name} (کپی)"
        clone.order = section.order + 1
        clone.created_by = clone.updated_by = request.user
        clone.save()
        log(request, AuditLog.Action.CREATE, clone)
        messages.success(request, "بخش کپی شد.")
    elif action == "toggle":
        if not section.is_active:
            try:
                section.type_def.clean(section.data)
            except ValidationError:
                messages.error(request, "ابتدا فیلدهای الزامی این بخش را تکمیل کنید.")
                return redirect("dashboard:page_builder", pk=page.pk)
        section.is_active = not section.is_active
        section.updated_by = request.user
        section.save()
        log(request, AuditLog.Action.UPDATE, section, {"is_active": section.is_active})
    elif action == "delete":
        if not can(request.user, "pages", "delete") and not can(request.user, "pages", "edit"):
            raise PermissionDenied
        log(request, AuditLog.Action.DELETE, section)
        section.delete()
        messages.success(request, "بخش حذف شد.")
    elif action in ("up", "down"):
        rows = list(page.section_rows())
        idx = rows.index(section)
        swap = idx - 1 if action == "up" else idx + 1
        if 0 <= swap < len(rows):
            rows[idx], rows[swap] = rows[swap], rows[idx]
            for i, r in enumerate(rows):
                PageSection.objects.filter(pk=r.pk).update(order=i + 1)
            Page.objects.filter(pk=page.pk).update(has_unpublished_changes=True)
    return redirect("dashboard:page_builder", pk=page.pk)


def _preview_response(request, page, section_dicts, device=None):
    html = render_sections(section_dicts, request, preview=True)
    return render(request, "frontend/page.html", {"page": page, "sections_html": html, "is_preview": True, "seo": None})


@dashboard_view("pages", "view")
def page_preview(request, pk):
    """Draft preview (current unpublished sections). Only for dashboard users with view rights."""
    page = _page(pk)
    response = _preview_response(request, page, page.draft_snapshot())
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@dashboard_view("pages", "view")
def page_preview_frame(request, pk):
    page = _page(pk)
    return render(request, "dashboard/pages/preview_frame.html", {"page": page, "src": reverse("dashboard:page_preview", args=[page.pk])})


@require_POST
@dashboard_view("pages", "view")
def section_live_preview(request, pk, sid):
    """Renders UNSAVED section data (validated) so editors can preview before saving."""
    page = _page(pk)
    section = get_object_or_404(PageSection, pk=sid, page=page)
    _guard_custom_code(request, section.section_type)
    try:
        raw = json.loads(request.POST.get("data") or "{}")
        cleaned = section.type_def.clean(raw)
    except (json.JSONDecodeError, ValidationError) as e:
        msgs = getattr(e, "messages", ["داده نامعتبر"])
        return render(request, "dashboard/pages/preview_error.html", {"errors": msgs}, status=400)
    meta = SectionMetaForm(request.POST, instance=section, allow_css=can(request.user, "custom_code"))
    style = {f: getattr(section, f) for f in PageSection.STYLE_FIELDS}
    if meta.is_valid():
        style = {f: meta.cleaned_data.get(f, style[f]) for f in PageSection.STYLE_FIELDS}
    section.refresh_from_db()  # is_valid() mutated the instance; never persist from preview
    d = {"id": section.pk, "type": section.section_type, "name": section.admin_name, "data": cleaned, "style": style}
    response = _preview_response(request, page, [d])
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_POST
@dashboard_view("pages", "edit")
def revision_restore(request, pk, rid):
    page = _page(pk)
    revision = get_object_or_404(PageRevision, pk=rid, page=page)
    revision.restore(request.user)
    log(request, AuditLog.Action.RESTORE, page, {"revision": rid})
    messages.success(request, "نسخه انتخابی به‌عنوان پیش‌نویس بازگردانی شد. برای نمایش عمومی، صفحه را منتشر کنید.")
    return redirect("dashboard:page_builder", pk=page.pk)


@dashboard_view("pages", "view")
def revision_detail(request, pk, rid):
    page = _page(pk)
    revision = get_object_or_404(PageRevision, pk=rid, page=page)
    return render(request, "dashboard/pages/revision.html", {"page": page, "revision": revision, "registry": REGISTRY,
                                                             "snapshot_json": json.dumps(revision.snapshot, ensure_ascii=False, indent=2, default=str)})
