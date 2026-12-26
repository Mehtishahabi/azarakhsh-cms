from django.core.exceptions import ValidationError


def validate_link(value):
    """Internal path, http(s), mailto or tel — never javascript: or protocol-relative URLs."""
    v = (value or "").strip()
    if not v:
        return
    if v.startswith("#"):
        return
    if v.startswith("/") and not v.startswith("//"):
        return
    if v.lower().startswith(("https://", "http://", "mailto:", "tel:")):
        return
    raise ValidationError("لینک باید با / یا https:// یا mailto: یا tel: شروع شود.")
