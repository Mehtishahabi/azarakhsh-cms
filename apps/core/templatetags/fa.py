"""Builtin template filters/tags for Persian display and media rendering."""
from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from apps.core.jalali import format_jalali, to_fa_digits

register = template.Library()


@register.filter
def fa_digits(value):
    return to_fa_digits(value) if value not in (None, "") else ""


@register.filter
def jdate(value, arg=""):
    return format_jalali(value, with_time="time" in arg, numeric="numeric" in arg)


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.simple_tag
def picture(asset, css_class="", sizes="100vw", eager=False, alt=None):
    """Responsive <picture> with WebP source, intrinsic size (no CLS) and lazy loading."""
    if not asset or not getattr(asset, "file", None):
        return ""
    alt_text = asset.alt_text if alt is None else alt
    loading = "eager" if eager else "lazy"
    priority = ' fetchpriority="high"' if eager else ""
    dims = f' width="{asset.width}" height="{asset.height}"' if asset.width and asset.height else ""
    from django.core.files.storage import default_storage
    variants = getattr(asset, "responsive_images", None) or []
    webp = ""
    if variants:
        srcset = ", ".join(f"{default_storage.url(item['name'])} {int(item['width'])}w" for item in variants)
        webp = format_html('<source type="image/webp" srcset="{}" sizes="{}">', srcset, sizes)
    elif getattr(asset, "webp_file", None):
        webp = format_html('<source type="image/webp" srcset="{}">', asset.webp_file.url)
    img = format_html(
        '<img src="{}" alt="{}" class="{}" loading="{}" decoding="async" sizes="{}"{}{}>',
        asset.file.url, alt_text, css_class, loading, sizes, mark_safe(dims), mark_safe(priority),
    )
    return format_html("<picture>{}{}</picture>", webp, img)


@register.filter
def field_type(bound_field):
    return bound_field.field.widget.__class__.__name__


@register.simple_tag
def icon(name, size=24, css_class="icon", label=None):
    from apps.core.icons import svg_icon

    return svg_icon(name, size, css_class, label)


@register.simple_tag
def css_vars(mapping):
    """Render validated theme variables as CSS declarations (defence in depth: drop any value
    containing characters that could break out of a declaration or the <style> element)."""
    unsafe = set("<>{};\\")
    return mark_safe("".join(f"{k}:{v};" for k, v in mapping.items() if k.startswith("--") and not unsafe & set(str(v))))


@register.filter
def video_type(asset):
    return getattr(asset, "mime_type", "") or "video/mp4"


@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    params = context["request"].GET.copy()
    for k, v in kwargs.items():
        params[k] = v
    return params.urlencode()


@register.filter
def percent_to_ratio(value, default=35):
    """35 → '0.35' (overlay opacity); clamps to 0..0.9."""
    try:
        v = int(value if value not in (None, "") else default)
    except (TypeError, ValueError):
        v = int(default)
    return f"{max(0, min(v, 90)) / 100:.2f}"


@register.filter
def fa_number(value):
    """1250000 → '۱٬۲۵۰٬۰۰۰' (Persian digits with thousands separators)."""
    try:
        return to_fa_digits(f"{int(value):,}".replace(",", "٬"))
    except (TypeError, ValueError):
        return ""


@register.simple_tag
def first_of(*values):
    """First truthy value as the object itself (unlike {% firstof %}, which renders to a string)."""
    return next((v for v in values if v), None)


_SPACING = {"tight": "-.02em", "normal": "0", "wide": ".08em", "wider": ".18em"}
_COLORS = {"light": "#fff", "dark": "#0a0a0a", "primary": "var(--color-primary)", "secondary": "var(--color-secondary)"}
_BGS = {"black": "#000", "white": "#fff", "surface": "var(--color-surface)", "primary": "var(--color-primary)", "primary_dark": "var(--color-primary-dark)"}


@register.simple_tag
def cine_vars(s):
    """Per-section design settings → CSS custom properties. Only whitelisted/int values reach CSS."""
    if not s:
        return ""
    out = []

    def num(key, lo, hi):
        try:
            v = int(s.get(key))
        except (TypeError, ValueError):
            return None
        return v if lo <= v <= hi else None

    if (r := num("d_radius", 0, 80)) is not None:
        out.append(f"--d-radius:{r}px")
    if s.get("d_bg") in _BGS:
        out.append(f"--d-bg:{_BGS[s['d_bg']]}")
    if s.get("d_color") in _COLORS:
        out.append(f"--d-color:{_COLORS[s['d_color']]}")
    for prefix, font_key in (("t", "d_title_font"), ("b", "d_text_font")):
        fam = s.get(font_key)
        stack = getattr(fam, "css_stack", "")
        if stack and not any(c in stack for c in ";{}<>\\"):
            out.append(f"--d-{prefix}font:{stack}")
    if (ts := num("d_title_size", 12, 240)) is not None:
        out += [f"--d-tsize:{ts}px", f"--d-tsize-m:{max(18, round(ts * .55))}px"]
    if (bs := num("d_text_size", 10, 48)) is not None:
        out += [f"--d-bsize:{bs}px", f"--d-bsize-m:{max(12, round(bs * .9))}px"]
    if s.get("d_title_weight") in {"300", "400", "500", "700", "900"}:
        out.append(f"--d-tweight:{s['d_title_weight']}")
    for prefix, key in (("t", "d_title_style"), ("b", "d_text_style")):
        v = s.get(key) or ""
        if v in {"normal", "italic", "upper", "upper-italic"}:
            out.append(f"--d-{prefix}style:{'italic' if 'italic' in v else 'normal'}")
            out.append(f"--d-{prefix}case:{'uppercase' if 'upper' in v else 'none'}")
    for prefix, key in (("t", "d_title_spacing"), ("b", "d_text_spacing")):
        if s.get(key) in _SPACING:
            out.append(f"--d-{prefix}spacing:{_SPACING[s[key]]}")
    import re as _re

    aligns = {"right": "right", "center": "center", "left": "left"}
    lines = {"tight": "1.05", "normal": "1.3", "relaxed": "1.7", "loose": "2.1"}
    shadows = {"none": "none", "soft": "0 2px 18px rgba(0,0,0,.35)", "strong": "0 4px 28px rgba(0,0,0,.75)", "glow": "0 0 24px rgba(255,255,255,.45)"}
    title_align = s.get("d_title_align") if s.get("d_title_align") in aligns else s.get("d_text_align")  # title follows text if unset
    if title_align in aligns:
        out.append(f"--d-talign:{aligns[title_align]}")
    if s.get("d_text_align") in aligns:
        out.append(f"--d-balign:{aligns[s['d_text_align']]}")
    for prefix, k in (("t", "d_title_line"), ("b", "d_text_line")):
        if s.get(k) in lines:
            out.append(f"--d-{prefix}line:{lines[s[k]]}")
    for prefix, k in (("t", "d_title_color"), ("b", "d_text_color")):
        v = s.get(k) or ""
        if _re.fullmatch(r"#[0-9A-Fa-f]{6}", v):
            out.append(f"--d-{prefix}color:{v}")
    if s.get("d_title_decoration") in {"underline", "overline", "line-through"}:
        out.append(f"--d-tdeco:{s['d_title_decoration']}")
    if s.get("d_title_shadow") in shadows:
        out.append(f"--d-tshadow:{shadows[s['d_title_shadow']]}")
    if s.get("d_text_weight") in {"300", "400", "500", "700"}:
        out.append(f"--d-bweight:{s['d_text_weight']}")
    for key, var, lo, hi in (("d_title_gap", "tgap", 0, 200), ("d_title_width", "twidth", 200, 2000), ("d_pad_top", "padt", 0, 400), ("d_pad_bottom", "padb", 0, 400)):
        if (v := num(key, lo, hi)) is not None:
            out.append(f"--d-{var}:{v}px")
    return ";".join(out) + (";" if out else "")


@register.simple_tag
def static_v(path):
    """Static URL + ?v=<file mtime>: browsers fetch the new file as soon as it changes (no stale CSS/JS)."""
    import os

    from django.contrib.staticfiles import finders
    from django.templatetags.static import static

    url = static(path)
    found = finders.find(path)
    if found and not isinstance(found, list):
        try:
            return f"{url}?v={int(os.path.getmtime(found))}"
        except OSError:
            pass
    return url
