import os
import zipfile

from django import forms

from apps.contacts.forms import SpamProtectedForm

from .models import CareerApplication

MAX_RESUME_SIZE = 5 * 1024 * 1024


def validate_resume(f):
    ext = os.path.splitext(f.name)[1].lower()
    if f.size > MAX_RESUME_SIZE:
        raise forms.ValidationError("حداکثر حجم رزومه ۵ مگابایت است.")
    f.seek(0)
    head = f.read(8)
    f.seek(0)
    if ext == ".pdf" and head.startswith(b"%PDF-"):
        return "pdf"
    if ext == ".docx" and head.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(f) as z:
                names = set(z.namelist())
                if "[Content_Types].xml" in names and any(n.startswith("word/") for n in names) and not any(n.lower().endswith(".bin") and "vbaProject" in n for n in names):
                    return "docx"
        except zipfile.BadZipFile:
            pass
        finally:
            f.seek(0)
    raise forms.ValidationError("فقط فایل PDF یا DOCX معتبر پذیرفته می‌شود.")


class ApplicationForm(SpamProtectedForm, forms.ModelForm):
    class Meta:
        model = CareerApplication
        fields = ["full_name", "phone", "email", "description", "resume"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4}), "resume": forms.ClearableFileInput(attrs={"accept": ".pdf,.docx"})}

    def clean_resume(self):
        f = self.cleaned_data.get("resume")
        if f:
            validate_resume(f)
        return f
