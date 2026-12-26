import re
import time

from django import forms
from django.core import signing

from .models import ContactSubmission, CooperationRequest

PHONE_RE = re.compile(r"^[+0-9۰-۹\-\s()]{7,20}$")
FA_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
MIN_FILL_SECONDS = 3


class SpamProtectedForm(forms.Form):
    """Honeypot field + signed render timestamp (bots submit instantly or fill hidden fields)."""

    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}), label="Website")
    form_token = forms.CharField(widget=forms.HiddenInput)
    consent = forms.BooleanField(label="رضایت", required=True, error_messages={"required": "برای ارسال فرم، تأیید حریم خصوصی لازم است."})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.initial["form_token"] = signing.dumps(int(time.time()), salt="form-ts")
        for name, field in self.fields.items():
            if not isinstance(field.widget, (forms.HiddenInput, forms.CheckboxInput)):
                field.widget.attrs.setdefault("class", "field-input")

    def clean(self):
        data = super().clean()
        if data.get("website"):
            raise forms.ValidationError("ارسال نامعتبر است.", code="spam")
        try:
            ts = signing.loads(self.data.get("form_token", ""), salt="form-ts", max_age=60 * 60 * 6)
        except signing.BadSignature:
            raise forms.ValidationError("مهلت فرم به پایان رسیده است؛ لطفاً صفحه را تازه کنید.", code="expired")
        if time.time() - ts < MIN_FILL_SECONDS:
            raise forms.ValidationError("ارسال نامعتبر است.", code="spam")
        return data

    @property
    def is_spam(self):
        return any(e.code == "spam" for e in self.non_field_errors().as_data())

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").translate(FA_TO_EN).strip()
        if not PHONE_RE.match(phone):
            raise forms.ValidationError("شماره تماس معتبر نیست.")
        return phone


class ContactForm(SpamProtectedForm, forms.ModelForm):
    class Meta:
        model = ContactSubmission
        fields = ["full_name", "phone", "email", "subject", "message", "request_type", "product"]
        widgets = {"message": forms.Textarea(attrs={"rows": 5}), "request_type": forms.HiddenInput, "product": forms.HiddenInput}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["request_type"].required = False
        self.fields["product"].required = False

    def clean_request_type(self):
        v = self.cleaned_data.get("request_type") or "contact"
        return v if v in dict(ContactSubmission._meta.get_field("request_type").choices) else "contact"

    def clean_product(self):
        product = self.cleaned_data.get("product")
        return product if product and product.is_live else None


class CooperationForm(SpamProtectedForm, forms.ModelForm):
    class Meta:
        model = CooperationRequest
        fields = ["cooperation_type", "company_name", "full_name", "phone", "email", "city", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 5})}
