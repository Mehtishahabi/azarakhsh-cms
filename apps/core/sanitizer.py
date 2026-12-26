"""Allowlist HTML sanitizer built on the standard library.

Everything not explicitly allowed is dropped: unknown tags are unwrapped (text kept), dangerous
containers (script/style/iframe/...) are removed with their content, attributes are filtered per
tag, and URLs must use a safe scheme. Output is always well-formed.
"""
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

ALLOWED_TAGS = {
    "p", "br", "hr", "h2", "h3", "h4", "h5", "h6", "strong", "b", "em", "i", "u", "s", "sub", "sup",
    "ul", "ol", "li", "a", "blockquote", "code", "pre", "span",
    "table", "thead", "tbody", "tfoot", "tr", "th", "td", "caption",
    "img", "figure", "figcaption", "video", "source",
}
VOID_TAGS = {"br", "hr", "img", "source"}
DROP_WITH_CONTENT = {"script", "style", "iframe", "object", "embed", "noscript", "template", "svg", "math", "form", "textarea", "select", "button", "head", "title"}
ALLOWED_ATTRS = {
    "a": {"href", "title", "rel", "target"},
    "img": {"src", "alt", "title", "width", "height", "loading"},
    "video": {"src", "poster", "controls", "width", "height", "preload", "playsinline", "muted"},
    "source": {"src", "type"},
    "th": {"colspan", "rowspan", "scope"},
    "td": {"colspan", "rowspan"},
    "*": {"dir", "id"},
}
URL_ATTRS = {"href", "src", "poster"}
SAFE_SCHEMES = {"http", "https", "mailto", "tel", ""}


def _safe_url(value):
    value = (value or "").strip()
    cleaned = "".join(ch for ch in value if ch.isprintable() and not ch.isspace())
    scheme = urlparse(cleaned).scheme.lower()
    if scheme not in SAFE_SCHEMES:
        return None
    if cleaned.startswith("//"):
        return None
    return value


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.stack = []
        self.drop_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in DROP_WITH_CONTENT:
            if tag not in VOID_TAGS:
                self.drop_depth += 1
            return
        if self.drop_depth or tag not in ALLOWED_TAGS:
            return
        allowed = ALLOWED_ATTRS.get(tag, set()) | ALLOWED_ATTRS["*"]
        parts = []
        for name, value in attrs:
            name = name.lower()
            if name not in allowed or name.startswith("on"):
                continue
            if value is None:
                if name in {"controls", "playsinline", "muted"}:
                    parts.append(name)
                continue
            if name in URL_ATTRS:
                value = _safe_url(value)
                if value is None:
                    continue
            if name == "target" and value not in ("_blank", "_self"):
                continue
            parts.append(f'{name}="{escape(value, quote=True)}"')
        if tag == "a" and any(p.startswith('target="_blank"') for p in parts):
            parts = [p for p in parts if not p.startswith("rel=")] + ['rel="noopener noreferrer"']
        if tag == "img" and not any(p.startswith("loading=") for p in parts):
            parts.append('loading="lazy"')
        self.out.append(f"<{tag}{' ' if parts else ''}{' '.join(parts)}>")
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID_TAGS and tag.lower() in ALLOWED_TAGS and not self.drop_depth:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in DROP_WITH_CONTENT:
            self.drop_depth = max(0, self.drop_depth - 1)
            return
        if self.drop_depth or tag not in ALLOWED_TAGS or tag in VOID_TAGS:
            return
        if tag in self.stack:
            while self.stack:
                open_tag = self.stack.pop()
                self.out.append(f"</{open_tag}>")
                if open_tag == tag:
                    break

    def handle_data(self, data):
        if not self.drop_depth:
            self.out.append(escape(data, quote=False))

    def close(self):
        super().close()
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


def sanitize_html(value):
    if not value:
        return ""
    parser = _Sanitizer()
    parser.feed(str(value))
    return parser.close()


def strip_tags_text(value):
    """Plain text from HTML (used for excerpts and search)."""
    from django.utils.html import strip_tags

    return strip_tags(value or "")
