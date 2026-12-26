"""Slides, menu items, product specs/gallery — child objects managed inside their parents."""
import json

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import can
from apps.audit.models import AuditLog, log
from apps.core.context_processors import clear_public_caches
from apps.media_library.models import MediaAsset
from apps.navigation.models import Menu, MenuItem
from apps.products.models import Product, ProductFeature, ProductMedia, ProductSpecification
from apps.sliders.models import Slide, Slider

from ..forms import MenuItemForm, SlideForm
from ..mixins import dashboard_view


def _reorder(request, queryset):
    try:
        ids = [int(i) for i in json.loads(request.body or "[]")]
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({"ok": False}, status=400)
    owned = set(queryset.values_list("pk", flat=True))
    if not set(ids) <= owned:
        return JsonResponse({"ok": False, "error": "شناسه نامعتبر"}, status=400)
    with transaction.atomic():
        for i, pk in enumerate(ids):
            queryset.filter(pk=pk).update(order=i + 1)
    clear_public_caches()
    return JsonResponse({"ok": True})


# ------------------------------------------------------------------ slides
@dashboard_view("sliders", "view")
def slide_form(request, slider_pk, pk=None):
    slider = get_object_or_404(Slider, pk=slider_pk)
    slide = get_object_or_404(Slide, pk=pk, slider=slider) if pk else None
    form = SlideForm(request.POST or None, instance=slide)
    if request.method == "POST":
        if not can(request.user, "sliders", "edit"):
            raise PermissionDenied
        if form.is_valid():
            obj = form.save(commit=False)
            obj.slider = slider
            if not pk:
                obj.order = slider.slides.count() + 1
            obj.save()
            slider.updated_by = request.user
            slider.save()
            log(request, AuditLog.Action.UPDATE if pk else AuditLog.Action.CREATE, obj)
            messages.success(request, "اسلاید ذخیره شد.")
            return redirect("dashboard:sliders_edit", pk=slider.pk)
    return render(request, "dashboard/sliders/slide_form.html", {"slider": slider, "slide": slide, "form": form})


@require_POST
@dashboard_view("sliders", "edit")
def slide_delete(request, slider_pk, pk):
    slide = get_object_or_404(Slide, pk=pk, slider_id=slider_pk)
    log(request, AuditLog.Action.DELETE, slide)
    slide.delete()
    messages.success(request, "اسلاید حذف شد.")
    return redirect("dashboard:sliders_edit", pk=slider_pk)


@require_POST
@dashboard_view("sliders", "edit")
def slide_reorder(request, slider_pk):
    return _reorder(request, Slide.objects.filter(slider_id=slider_pk))


# ------------------------------------------------------------------ menus
@dashboard_view("menus", "view")
def menu_item_form(request, menu_pk, pk=None):
    menu = get_object_or_404(Menu, pk=menu_pk)
    item = get_object_or_404(MenuItem, pk=pk, menu=menu) if pk else None
    form = MenuItemForm(request.POST or None, instance=item, menu=menu)
    if request.method == "POST":
        if not can(request.user, "menus", "edit"):
            raise PermissionDenied
        if form.is_valid():
            obj = form.save(commit=False)
            obj.menu = menu
            if not pk:
                obj.order = menu.items.count() + 1
            obj.save()
            clear_public_caches()
            log(request, AuditLog.Action.UPDATE if pk else AuditLog.Action.CREATE, obj)
            messages.success(request, "آیتم منو ذخیره شد.")
            return redirect("dashboard:menus_edit", pk=menu.pk)
    return render(request, "dashboard/menus/item_form.html", {"menu": menu, "item": item, "form": form})


@require_POST
@dashboard_view("menus", "edit")
def menu_item_delete(request, menu_pk, pk):
    item = get_object_or_404(MenuItem, pk=pk, menu_id=menu_pk)
    log(request, AuditLog.Action.DELETE, item)
    item.delete()
    clear_public_caches()
    messages.success(request, "آیتم حذف شد.")
    return redirect("dashboard:menus_edit", pk=menu_pk)


@require_POST
@dashboard_view("menus", "edit")
def menu_reorder(request, menu_pk):
    """Payload: [{"id":1,"parent":null}, ...] in visual order (drag & drop, nesting)."""
    menu = get_object_or_404(Menu, pk=menu_pk)
    try:
        rows = json.loads(request.body or "[]")
        rows = [(int(r["id"]), int(r["parent"]) if r.get("parent") else None) for r in rows]
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return JsonResponse({"ok": False}, status=400)
    owned = set(menu.items.values_list("pk", flat=True))
    if any(i not in owned or (p is not None and p not in owned) or p == i for i, p in rows):
        return JsonResponse({"ok": False, "error": "شناسه نامعتبر"}, status=400)
    parents = dict(rows)
    for i, _ in rows:  # cycle + depth check
        seen, node, depth = set(), parents.get(i), 0
        while node:
            if node in seen or node == i:
                return JsonResponse({"ok": False, "error": "ساختار حلقوی"}, status=400)
            seen.add(node)
            node, depth = parents.get(node), depth + 1
        if depth > 2:
            return JsonResponse({"ok": False, "error": "حداکثر سه سطح"}, status=400)
    with transaction.atomic():
        for order, (i, p) in enumerate(rows):
            MenuItem.objects.filter(pk=i, menu=menu).update(order=order + 1, parent_id=p)
    clear_public_caches()
    log(request, AuditLog.Action.UPDATE, menu, {"reordered": True})
    return JsonResponse({"ok": True})


# ------------------------------------------------------------------ product children
@require_POST
@dashboard_view("products", "edit")
def product_children(request, pk):
    """Saves specifications, features and gallery of a product from the structured editors."""
    product = get_object_or_404(Product, pk=pk)
    from ..workflow import can_edit_object

    if not can_edit_object(request.user, "products", product, ["publish"]):
        raise PermissionDenied
    try:
        specs = json.loads(request.POST.get("specs") or "[]")
        features = json.loads(request.POST.get("features") or "[]")
        gallery = [int(x) for x in json.loads(request.POST.get("gallery") or "[]")]
    except (ValueError, TypeError, json.JSONDecodeError):
        messages.error(request, "داده نامعتبر است.")
        return redirect("dashboard:products_edit", pk=pk)
    with transaction.atomic():
        product.specifications.all().delete()
        for i, s in enumerate(specs[:80]):
            name, value = str(s.get("name", "")).strip()[:120], str(s.get("value", "")).strip()[:200]
            if name and value:
                ProductSpecification.objects.create(product=product, name=name, value=value, unit=str(s.get("unit", "")).strip()[:40], order=i)
        product.features.all().delete()
        from apps.cms.sections import ICON_CHOICES

        icons = {c[0] for c in ICON_CHOICES}
        for i, f in enumerate(features[:30]):
            title = str(f.get("title", "")).strip()[:150]
            if title:
                ProductFeature.objects.create(product=product, title=title, icon=f.get("icon") if f.get("icon") in icons else "check", order=i)
        product.gallery.all().delete()
        valid = set(MediaAsset.objects.filter(pk__in=gallery, kind__in=["image", "video"]).values_list("pk", flat=True))
        for i, mid in enumerate(dict.fromkeys(gallery)):
            if mid in valid:
                ProductMedia.objects.create(product=product, media_id=mid, order=i)
        product.updated_by = request.user
        product.save()
    log(request, AuditLog.Action.UPDATE, product, {"specs": len(specs), "features": len(features), "gallery": len(valid)})
    messages.success(request, "مشخصات، ویژگی‌ها و گالری ذخیره شد.")
    return redirect("dashboard:products_edit", pk=pk)
