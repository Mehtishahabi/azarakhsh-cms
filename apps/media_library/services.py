"""Upload validation (real content sniffing), hashing, image variants and usage lookup."""
import hashlib
import io
import os

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import models
from PIL import Image, ImageOps, UnidentifiedImageError

IMAGE_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
VIDEO_EXTENSIONS = {".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime"}
DOCUMENT_EXTENSIONS = {".pdf": "application/pdf"}
AUDIO_EXTENSIONS = {".mp3": "audio/mpeg"}
THUMB_SIZE = (480, 480)


def _head(f, n=64):
    pos = f.tell() if hasattr(f, "tell") else 0
    f.seek(0)
    data = f.read(n)
    f.seek(pos)
    return data


def sniff_video(head):
    if len(head) >= 12 and head[4:8] == b"ftyp":
        brand = head[8:12]
        return "video/quicktime" if brand == b"qt  " else "video/mp4"
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return "video/webm"
    return None


def is_mp3(head):
    return head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)


def is_pdf(head):
    return head[:5] == b"%PDF-"


def file_sha256(f):
    h = hashlib.sha256()
    f.seek(0)
    for chunk in iter(lambda: f.read(1024 * 1024), b""):
        h.update(chunk)
    f.seek(0)
    return h.hexdigest()


def validate_upload(uploaded):
    """Return (kind, mime, width, height). Raises ValidationError for anything unsafe."""
    ext = os.path.splitext(uploaded.name)[1].lower()
    head = _head(uploaded)
    if ext in IMAGE_EXTENSIONS:
        if uploaded.size > settings.MAX_IMAGE_UPLOAD_SIZE:
            raise ValidationError(f"حداکثر حجم تصویر {settings.MAX_IMAGE_UPLOAD_SIZE // (1024 * 1024)} مگابایت است.")
        try:
            uploaded.seek(0)
            img = Image.open(uploaded)
            img.verify()
            uploaded.seek(0)
            img = Image.open(uploaded)
            fmt, (w, h) = img.format, img.size
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise ValidationError("فایل تصویر معتبر نیست.")
        finally:
            uploaded.seek(0)
        if fmt not in IMAGE_FORMATS:
            raise ValidationError("فرمت تصویر پشتیبانی نمی‌شود.")
        if w * h > settings.MAX_IMAGE_PIXELS or w > 12000 or h > 12000:
            raise ValidationError("ابعاد تصویر بیش از حد مجاز است.")
        return "image", IMAGE_FORMATS[fmt], w, h
    if ext in VIDEO_EXTENSIONS:
        if uploaded.size > settings.MAX_VIDEO_UPLOAD_SIZE:
            raise ValidationError(f"حداکثر حجم ویدیو {settings.MAX_VIDEO_UPLOAD_SIZE // (1024 * 1024)} مگابایت است.")
        mime = sniff_video(head)
        if not mime:
            raise ValidationError("محتوای فایل با یک ویدیوی معتبر MP4/WebM/MOV مطابقت ندارد.")
        return "video", mime, None, None
    if ext in AUDIO_EXTENSIONS:
        if uploaded.size > settings.MAX_DOCUMENT_UPLOAD_SIZE:
            raise ValidationError("حجم فایل صوتی بیش از حد مجاز است.")
        if not is_mp3(head):
            raise ValidationError("فایل MP3 معتبر نیست.")
        return "audio", "audio/mpeg", None, None
    if ext in DOCUMENT_EXTENSIONS:
        if uploaded.size > settings.MAX_DOCUMENT_UPLOAD_SIZE:
            raise ValidationError("حجم سند بیش از حد مجاز است.")
        if not is_pdf(head):
            raise ValidationError("فایل PDF معتبر نیست.")
        return "document", "application/pdf", None, None
    raise ValidationError("این نوع فایل مجاز نیست. فرمت‌های مجاز: JPG, PNG, WebP, GIF, MP4, WebM, MOV, MP3, PDF")


def build_image_variants(asset):
    """Create thumbnail + WebP variant. Original is preserved untouched."""
    if asset.kind != "image" or not asset.file:
        return
    with asset.file.open("rb") as fh:
        img = Image.open(fh)
        img.load()
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA" if "A" in img.getbands() or "transparency" in img.info else "RGB")
    base = os.path.splitext(os.path.basename(asset.file.name))[0]
    thumb = img.copy()
    thumb.thumbnail(THUMB_SIZE)
    buf = io.BytesIO()
    thumb.save(buf, "WEBP", quality=80)
    if not asset.thumbnail:
        asset.thumbnail.save(f"{base}-thumb.webp", ContentFile(buf.getvalue()), save=False)
    if not asset.webp_file and asset.mime_type != "image/webp" and asset.mime_type != "image/gif":
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=82, method=4)
        asset.webp_file.save(f"{base}.webp", ContentFile(buf.getvalue()), save=False)

    # Width variants keep the original aspect ratio. Animated GIFs keep their original.
    if asset.mime_type != "image/gif":
        from django.core.files.storage import default_storage
        import uuid
        variants = []
        for target in (480, 800, 1280, 1920):
            width = min(target, img.width)
            if any(item["width"] == width for item in variants):
                continue
            resized = img.copy()
            resized.thumbnail((width, 12000), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            resized.save(buf, "WEBP", quality=80, method=4)
            name = default_storage.save(f"library/responsive/{uuid.uuid4().hex}.webp", ContentFile(buf.getvalue()))
            variants.append({"width": resized.width, "name": name})
        asset.responsive_images = variants



def find_duplicate(sha):
    from .models import MediaAsset

    return MediaAsset.objects.filter(sha256=sha).first()


def find_usages(asset):
    """Every place an asset is referenced: FK fields across models and media ids inside section JSON."""
    from .models import MediaAsset

    usages = []
    for model in apps.get_models():
        for field in model._meta.get_fields():
            if isinstance(field, models.ForeignKey) and field.related_model is MediaAsset and model is not MediaAsset:
                for obj in model._default_manager.filter(**{field.name: asset})[:50]:
                    usages.append({"model": model._meta.verbose_name, "object": str(obj), "field": field.verbose_name})
            elif isinstance(field, models.ManyToManyField) and field.related_model is MediaAsset:
                for obj in model._default_manager.filter(**{field.name: asset})[:50]:
                    usages.append({"model": model._meta.verbose_name, "object": str(obj), "field": field.verbose_name})
    from apps.cms.models import PageSection

    for section in PageSection.objects.select_related("page").all():
        if asset.pk in section.referenced_media_ids():
            usages.append({"model": "بخش صفحه", "object": f"{section.page} › {section.admin_name}", "field": section.get_section_type_display()})
    return usages
