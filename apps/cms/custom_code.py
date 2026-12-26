"""Rendering for the `custom_code` section: placeholder substitution + backend data for trusted admin code.

User code is never passed through the Django template engine (no SSTI); only `{{ key }}` placeholders,
`{{ key|raw }}` and a single-level `{{#items}}…{{/items}}` loop are supported.
"""
import json
import re

from django.utils.html import escape

LOOP_RE = re.compile(r"\{\{\s*#items\s*\}\}(.*?)\{\{\s*/items\s*\}\}", re.S)
VAR_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*(\|\s*raw\s*)?\}\}")


def _var_value(v):
    kind = v.get("kind")
    if kind == "media":
        m = v.get("media")
        return m.url if m else ""
    if kind == "bool":
        return bool(v.get("flag"))
    return v.get("value") or ""


def _items(source, limit):
    if not source:
        return []
    if source in ("products", "featured_products"):
        from apps.products.models import Product

        qs = Product.objects.live().select_related("main_image", "category")
        if source == "featured_products":
            qs = qs.filter(is_featured=True)
        return [{"title": p.name, "url": p.get_absolute_url(), "image": p.main_image.url if p.main_image else "",
                 "summary": getattr(p, "short_description", "") or "", "category": p.category.name if p.category else ""} for p in qs[:limit]]
    if source == "articles":
        from apps.blog.models import Article

        qs = Article.objects.live().select_related("featured_image", "category")
        return [{"title": a.title, "url": a.get_absolute_url(), "image": a.featured_image.url if a.featured_image else "",
                 "summary": getattr(a, "excerpt", "") or "", "category": a.category.name if a.category else ""} for a in qs[:limit]]
    if source == "product_categories":
        from apps.products.models import ProductCategory

        qs = ProductCategory.objects.filter(is_active=True).select_related("image")
        return [{"title": c.name, "url": c.get_absolute_url(), "image": c.image.url if c.image else "", "summary": "", "category": ""} for c in qs[:limit]]
    return []


def _sub(text, values):
    def repl(m):
        if m.group(1) not in values:
            return m.group(0)
        val = values[m.group(1)]
        val = "" if val is None else ("true" if val is True else "false" if val is False else str(val))
        return val if m.group(2) else escape(val)

    return VAR_RE.sub(repl, text)


def _safe_tag_body(code, tag):
    return re.sub(rf"</({tag})", r"<\/\1", code, flags=re.I)


def build_context(s, section_id):
    """`s` is the resolved section data (media ids already replaced by MediaAsset objects)."""
    root_id = f"cc-{section_id or 'preview'}"
    values = {v.get("key"): _var_value(v) for v in s.get("variables") or [] if v.get("key")}
    items = _items(s.get("data_source"), s.get("data_limit") or 6)
    base = {**values, "root": f"#{root_id}", "section_id": str(section_id or "")}

    html = LOOP_RE.sub(lambda m: "".join(_sub(m.group(1), {**base, **{k: v for k, v in it.items()}}) for it in items), s.get("html") or "")
    js_vars = json.dumps(values, ensure_ascii=False, default=str)
    js_items = json.dumps(items, ensure_ascii=False, default=str)
    return {
        "cc_root_id": root_id,
        "cc_html": _sub(html, base),
        "cc_css": _safe_tag_body(_sub(s.get("css") or "", base), "style"),
        "cc_js": _safe_tag_body(s.get("js") or "", "script"),
        "cc_vars_json": _safe_tag_body(js_vars, "script"),
        "cc_items_json": _safe_tag_body(js_items, "script"),
    }
