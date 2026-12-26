from django import forms

from apps.media_library.models import MediaAsset


class MediaPickerWidget(forms.Widget):
    """Hidden id input + live preview + "choose from library" modal (see dashboard.js)."""

    template_name = "dashboard/widgets/media_picker.html"

    def __init__(self, kind="image", multiple=False, attrs=None):
        self.kind, self.multiple = kind, multiple
        super().__init__(attrs)

    def format_value(self, value):
        if value in (None, "", []):
            return []
        values = value if isinstance(value, (list, tuple)) else [value]
        return [str(getattr(v, "pk", v)) for v in values]

    def value_from_datadict(self, data, files, name):
        if self.multiple:
            return [v for v in data.getlist(name) if v]
        return data.get(name) or None

    def value_omitted_from_data(self, data, files, name):
        return False

    def get_context(self, name, value, attrs):
        ctx = super().get_context(name, value, attrs)
        ids = [int(v) for v in self.format_value(value) if str(v).isdigit()]
        assets = {a.pk: a for a in MediaAsset.objects.filter(pk__in=ids)}
        ctx["widget"].update({"kind": self.kind, "multiple": self.multiple, "assets": [assets[i] for i in ids if i in assets]})
        return ctx


class RichTextWidget(forms.Textarea):
    template_name = "dashboard/widgets/richtext.html"

    def __init__(self, attrs=None):
        super().__init__(attrs={"rows": 14, **(attrs or {})})


class ColorWidget(forms.TextInput):
    input_type = "color"


class DateTimeLocalWidget(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, attrs=None):
        super().__init__(attrs, format="%Y-%m-%dT%H:%M")
