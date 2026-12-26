"""Turns stored section dicts into HTML. Templates come exclusively from the registry."""
import logging
import re
from collections import defaultdict

from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from apps.media_library.models import MediaAsset

from .sections import REGISTRY, Field

logger = logging.getLogger(__name__)
TEMPLATE_DIR = "components/sections/"
CINE_TYPES = {"cine_hero", "cine_frame", "cine_split", "cine_cta", "cine_cards", "cine_models", "cine_signature", "cine_notice"}


def _fonts(ids):
    from apps.settings_manager.models import FontFamily

    ids = {i for i in ids if isinstance(i, int)}
    return {f.pk: f for f in FontFamily.objects.prefetch_related("files").filter(pk__in=ids)} if ids else {}


def _font_ids(data, fields):
    for f in fields:
        v = data.get(f.name) if isinstance(data, dict) else None
        if f.type == "font" and v:
            yield v
        elif f.type == "list":
            for item in v or []:
                yield from _font_ids(item, f.item_fields)


def _resolve(data, fields, media, fonts=None):
    if fonts is None:
        fonts = _fonts(_font_ids(data, fields))
    # defaultdict: templates may reference fields of sibling section types (e.g. s.image|default:s.video).
    out = defaultdict(lambda: None, data)
    for f in fields:
        v = data.get(f.name)
        if f.type in Field.MEDIA_TYPES:
            out[f.name] = media.get(v) if v else None
        elif f.type == "list":
            out[f.name] = [_resolve(item, f.item_fields, media, fonts) for item in (v or [])]
        elif f.type == "font":
            out[f.name] = fonts.get(v) if v else None
    return out


def _dynamic(st, data):
    """Extra context for data-driven sections."""
    key = st.key
    if key in ("hero_slider", "mixed_slider"):
        from apps.sliders.models import Slider

        slider = Slider.objects.filter(pk=data.get("slider"), is_active=True).first()
        return {"slider": slider, "slides": list(slider.live_slides()) if slider else []}
    if key == "product_showcase":
        from apps.products.models import Product, ProductCategory

        limit = data.get("limit") or 6
        tabs = []
        for cat in ProductCategory.objects.filter(is_active=True, parent__isnull=True).select_related("image", "video"):
            products = list(Product.objects.live().filter(category__in=[cat, *cat.children.all()]).select_related("main_image")[:limit])
            if products:
                tabs.append({"category": cat, "products": products})
        return {"tabs": tabs}
    if key == "product_carousel":
        from apps.products.models import Product

        qs = Product.objects.live().select_related("main_image", "category")
        if data.get("category"):
            qs = qs.filter(category_id=data["category"])
        if data.get("featured_only"):
            qs = qs.filter(is_featured=True)
        return {"products": list(qs[: data.get("limit") or 8])}
    if key == "latest_articles":
        from apps.blog.models import Article

        qs = Article.objects.live().select_related("featured_image", "category")
        if data.get("category"):
            qs = qs.filter(category_id=data["category"])
        if data.get("featured_only"):
            qs = qs.filter(is_featured=True)
        return {"articles": list(qs[: data.get("limit") or 6])}
    if key == "contact_form":
        from apps.contacts.forms import ContactForm

        return {"contact_form": ContactForm()}
    return {}


def _with_custom_css(html, css, section_id):
    """Wraps a section in a layout-neutral scope element and appends its admin CSS."""
    from .custom_code import _safe_tag_body

    scope = f"sx-{section_id or 'preview'}"
    css = _safe_tag_body(re.sub(r"\{\{\s*root\s*\}\}", f"#{scope}", css), "style")
    return f'<div id="{scope}" class="section-scope" style="display:contents">{html}</div><style>{css}</style>'


def render_sections(section_dicts, request, preview=False):
    ids = set()
    font_ids = set()
    for d in section_dicts:
        st = REGISTRY.get(d.get("type"))
        if st:
            ids |= st.media_ids(d.get("data") or {})
            font_ids.update(_font_ids(d.get("data") or {}, st.fields))
    media = {m.pk: m for m in MediaAsset.objects.filter(pk__in=ids).select_related("poster")} if ids else {}
    fonts = _fonts(font_ids)
    parts, faq_items, prev_title = [], [], None
    for index, d in enumerate(section_dicts):
        st = REGISTRY.get(d.get("type"))
        if not st:
            continue
        data = d.get("data") or {}
        style = d.get("style") or {}
        try:
            ctx = {
                "s": _resolve(data, st.fields, media, fonts), "style": style, "type": st.key, "section_id": d.get("id"),
                "index": index, "is_first": index == 0, "preview": preview, "request": request,
                # Reference behaviour: consecutive sections with the same small title show it once.
                "hide_section_title": bool(data.get("section_title")) and data.get("section_title") == prev_title,
            }
            prev_title = data.get("section_title")
            ctx.update(_dynamic(st, data))
            if st.key == "custom_code":
                from .custom_code import build_context

                ctx.update(build_context(ctx["s"], d.get("id")))
            if st.key == "faq" and data.get("emit_schema"):
                faq_items += [(i.get("question"), i.get("answer")) for i in data.get("items") or []]
            html = render_to_string(TEMPLATE_DIR + st.template, ctx, request=request)
            if style.get("custom_css"):
                html = _with_custom_css(html, style["custom_css"], d.get("id"))
            parts.append(html)
        except Exception:
            logger.exception("section render failed: %s", d.get("id"))
            if preview:
                parts.append('<div class="section-error">خطا در نمایش این بخش</div>')
    request.faq_schema_items = faq_items
    if any(str(d.get("type", "")) in CINE_TYPES for d in section_dicts):
        from apps.core.themes import active_theme

        if active_theme(request) != "cinematic":
            # Cinematic sections placed on a page while another theme is active: load their scoped assets once.
            parts.insert(0, render_to_string("themes/cinematic/section_assets.html", {}, request=request))
    return mark_safe("".join(parts))
