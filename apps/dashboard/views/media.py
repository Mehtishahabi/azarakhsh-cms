import os

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import can
from apps.audit.models import AuditLog, log
from apps.media_library.models import MediaAsset, MediaFolder
from apps.media_library.services import build_image_variants, file_sha256, find_duplicate, find_usages, validate_upload

from ..forms import MediaEditForm
from ..mixins import dashboard_view


def _filtered(request):
    qs = MediaAsset.objects.select_related("folder", "uploaded_by")
    kind = request.GET.get("kind")
    if kind in dict(MediaAsset.Kind.choices):
        qs = qs.filter(kind=kind)
    folder = request.GET.get("folder")
    if folder and folder.isdigit():
        qs = qs.filter(folder_id=int(folder))
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(alt_text__icontains=q) | Q(original_name__icontains=q) | Q(caption__icontains=q))
    return qs


@dashboard_view("media", "view")
def library(request):
    page = Paginator(_filtered(request), 36).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "dashboard/media/library.html", {
        "page_obj": page, "folders": MediaFolder.objects.all(), "kinds": MediaAsset.Kind.choices, "query": params.urlencode(),
        "can_upload": can(request.user, "media", "create"), "can_delete": can(request.user, "media", "delete"),
    })


def store_upload(uploaded, user, folder=None, title=None):
    """Validate and persist one upload. Returns (asset, duplicate_of_existing)."""
    kind, mime, w, h = validate_upload(uploaded)
    sha = file_sha256(uploaded)
    dup = find_duplicate(sha)
    if dup:
        return dup, True
    asset = MediaAsset(kind=kind, mime_type=mime, width=w, height=h, size=uploaded.size, sha256=sha, folder=folder,
                       original_name=os.path.basename(uploaded.name)[:255], uploaded_by=user,
                       title=(title or os.path.splitext(os.path.basename(uploaded.name))[0])[:200])
    asset.file.save(uploaded.name, uploaded, save=False)
    try:
        build_image_variants(asset)
    except Exception:  # variants are an optimisation; original is kept
        pass
    asset.save()
    return asset, False


@require_POST
@dashboard_view("media", "create")
def upload(request):
    """Accepts one or many files (XHR with progress from the UI, or plain form post)."""
    folder = None
    if request.POST.get("folder", "").isdigit():
        folder = MediaFolder.objects.filter(pk=int(request.POST["folder"])).first()
    results = []
    for f in request.FILES.getlist("files"):
        try:
            asset, dup = store_upload(f, request.user, folder)
            if not dup:
                log(request, AuditLog.Action.CREATE, asset)
            results.append({"ok": True, "duplicate": dup, "id": asset.pk, "title": asset.title, "kind": asset.kind, "thumb": asset.thumb_url, "url": asset.url})
        except ValidationError as e:
            results.append({"ok": False, "name": f.name, "error": " ".join(e.messages)})
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"results": results}, status=200 if any(r["ok"] for r in results) else 400)
    for r in results:
        if r["ok"]:
            messages.success(request, f"«{r['title']}» " + ("قبلاً در کتابخانه وجود داشت (فایل تکراری)." if r["duplicate"] else "آپلود شد."))
        else:
            messages.error(request, f"{r['name']}: {r['error']}")
    return redirect("dashboard:media_library")


@dashboard_view("media", "view")
def detail(request, pk):
    asset = get_object_or_404(MediaAsset, pk=pk)
    form = MediaEditForm(request.POST or None, request.FILES or None, instance=asset)
    if request.method == "POST":
        if not can(request.user, "media", "edit"):
            raise PermissionDenied
        if form.is_valid():
            new_file = form.cleaned_data.get("replace_file")
            if new_file:
                try:
                    kind, mime, w, h = validate_upload(new_file)
                    if kind != asset.kind:
                        raise ValidationError("فایل جایگزین باید از همان نوع باشد.")
                except ValidationError as e:
                    form.add_error("replace_file", e)
            if form.is_valid():
                obj = form.save(commit=False)
                if new_file:
                    asset.delete_files()
                    obj.file.save(new_file.name, new_file, save=False)
                    obj.mime_type, obj.width, obj.height, obj.size = mime, w, h, new_file.size
                    obj.sha256 = file_sha256(new_file)
                    obj.thumbnail = obj.webp_file = obj.optimized_video = None
                    obj.responsive_images = []
                    obj.video_optimization_checked = False
                    build_image_variants(obj)
                obj.save()
                log(request, AuditLog.Action.UPDATE, obj, {"replaced_file": bool(new_file)})
                messages.success(request, "اطلاعات رسانه ذخیره شد.")
                return redirect("dashboard:media_detail", pk=asset.pk)
    return render(request, "dashboard/media/detail.html", {"asset": asset, "form": form, "usages": find_usages(asset),
                                                           "can_edit": can(request.user, "media", "edit"), "can_delete": can(request.user, "media", "delete")})


@require_POST
@dashboard_view("media", "delete")
def delete(request, pk):
    asset = get_object_or_404(MediaAsset, pk=pk)
    usages = find_usages(asset)
    if usages and request.POST.get("force") != "1":
        messages.error(request, f"این فایل در {len(usages)} محل استفاده شده است و حذف آن مجاز نیست.")
        return redirect("dashboard:media_detail", pk=asset.pk)
    title = asset.title
    asset.delete_files()
    asset.delete()
    log(request, AuditLog.Action.DELETE, None, repr_text=f"رسانه: {title}")
    messages.success(request, f"«{title}» حذف شد.")
    return redirect("dashboard:media_library")


@dashboard_view("media", "view")
def picker(request):
    """JSON feed for the media picker modal."""
    qs = _filtered(request)
    kind = request.GET.get("kind")
    if kind == "media":
        qs = qs.filter(kind__in=["image", "video"])
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    return JsonResponse({
        "items": [{"id": a.pk, "title": a.title, "kind": a.kind, "thumb": a.thumb_url, "url": a.url, "width": a.width, "height": a.height} for a in page.object_list],
        "has_next": page.has_next(), "page": page.number,
    })
