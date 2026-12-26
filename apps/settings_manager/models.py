import re

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

from apps.core.models import SingletonModel

hex_color = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "رنگ باید به شکل #RRGGBB باشد.")


def media_fk(verbose, kind="image"):
    return models.ForeignKey(
        "media_library.MediaAsset", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+", verbose_name=verbose, limit_choices_to={"kind": kind},
    )


class SiteSettings(SingletonModel):
    # General
    site_name_fa = models.CharField("نام فارسی سایت", max_length=150, default="هورشید تابان انرژی پایدار")
    site_name_en = models.CharField("نام انگلیسی سایت", max_length=150, default="Horsheed Taban Energy Paydar")
    tagline = models.CharField("توضیح کوتاه", max_length=250, blank=True)
    logo = media_fk("لوگوی اصلی")
    logo_light = media_fk("لوگوی روشن")
    logo_dark = media_fk("لوگوی تیره")
    favicon = media_fk("Favicon")
    domain = models.CharField("آدرس دامنه", max_length=200, blank=True)
    default_language = models.CharField("زبان پیش‌فرض", max_length=5, default="fa", choices=[("fa", "فارسی"), ("en", "English")])
    timezone = models.CharField("منطقه زمانی", max_length=50, default="Asia/Tehran")
    maintenance_mode = models.BooleanField("حالت نگهداری سایت", default=False)
    maintenance_message = models.TextField("پیام حالت نگهداری", default="سایت در حال به‌روزرسانی است. لطفاً کمی بعد مراجعه کنید.")
    # Company
    legal_name = models.CharField("نام رسمی شرکت", max_length=200, blank=True)
    about = models.TextField("درباره شرکت", blank=True)
    history = models.TextField("تاریخچه", blank=True)
    mission = models.TextField("مأموریت", blank=True)
    vision = models.TextField("چشم‌انداز", blank=True)
    values = models.TextField("ارزش‌ها", blank=True)
    # Contact
    phone = models.CharField("تلفن", max_length=50, blank=True)
    mobile = models.CharField("موبایل", max_length=50, blank=True)
    email = models.EmailField("ایمیل", blank=True)
    office_address = models.TextField("آدرس دفتر", blank=True)
    factory_address = models.TextField("آدرس کارخانه", blank=True)
    map_latitude = models.DecimalField("عرض جغرافیایی", max_digits=9, decimal_places=6, null=True, blank=True)
    map_longitude = models.DecimalField("طول جغرافیایی", max_digits=9, decimal_places=6, null=True, blank=True)
    working_hours = models.CharField("ساعات کاری", max_length=200, blank=True)
    whatsapp = models.CharField("واتس‌اپ (شماره بین‌المللی)", max_length=30, blank=True)
    notification_emails = models.CharField("ایمیل‌های دریافت اعلان فرم‌ها", max_length=500, blank=True, help_text="چند ایمیل را با کاما جدا کنید.")
    # Header
    header_cta_text = models.CharField("متن دکمه هدر", max_length=50, blank=True)
    header_cta_url = models.CharField("لینک دکمه هدر", max_length=300, blank=True)
    sticky_header = models.BooleanField("هدر چسبان", default=True)
    transparent_header_on_home = models.BooleanField("هدر شفاف روی Hero صفحه اصلی", default=True)
    show_search_in_header = models.BooleanField("نمایش جست‌وجو در هدر", default=True)
    header_show_social = models.BooleanField("نمایش شبکه‌های اجتماعی در هدر (دسکتاپ)", default=True)
    # Footer
    footer_about = models.TextField("توضیح شرکت در فوتر", blank=True)
    footer_logo = media_fk("لوگوی فوتر")
    copyright_text = models.CharField("متن کپی‌رایت", max_length=250, default="تمامی حقوق برای شرکت هورشید تابان انرژی پایدار محفوظ است.")
    copyright_link_text = models.CharField("بخش لینک‌دار متن کپی‌رایت", max_length=100, blank=True,
                                           help_text="عینِ بخشی از متن کپی‌رایت که باید لینک شود؛ مثلاً نام شرکت.")
    copyright_link_url = models.CharField("لینک بخش کپی‌رایت", max_length=300, blank=True)
    footer_show_contact = models.BooleanField("نمایش اطلاعات تماس در فوتر", default=True)
    footer_show_social = models.BooleanField("نمایش شبکه‌های اجتماعی در فوتر", default=True)
    footer_show_menu = models.BooleanField("نمایش ستون‌های لینک در فوتر", default=True)
    # Developer credit — editable only by superusers (enforced in the dashboard form).
    developer_credit_text = models.CharField("متن معرفی مجری", max_length=150, default="طراحی و توسعه توسط پردازش اطلاعات شهاب")
    developer_credit_url = models.URLField("لینک مجری", default="https://shahabsoftware.com")
    show_developer_credit = models.BooleanField("نمایش معرفی مجری", default=True)
    # Module toggles for sections that depend on verified client data
    enable_projects = models.BooleanField("فعال‌سازی پروژه‌ها", default=False)
    enable_careers = models.BooleanField("فعال‌سازی فرصت‌های شغلی", default=False)
    enable_blog = models.BooleanField("فعال‌سازی مقالات", default=True)

    def copyright_html(self):
        """Copyright text with the configured phrase (first occurrence) turned into a link."""
        from django.utils.html import escape, format_html
        from django.utils.safestring import mark_safe

        text, phrase, url = self.copyright_text or "", self.copyright_link_text.strip(), self.copyright_link_url.strip()
        if not (phrase and url and phrase in text):
            return escape(text)
        before, after = text.split(phrase, 1)
        external = url.lower().startswith(("http://", "https://"))
        link = format_html('<a href="{}"{}>{}</a>', url, mark_safe(' target="_blank" rel="noopener"') if external else "", phrase)
        return mark_safe(escape(before) + link + escape(after))

    class Meta:
        verbose_name = "تنظیمات سایت"
        verbose_name_plural = "تنظیمات سایت"
        permissions = [
            ("manage_general_settings", "مدیریت تنظیمات عمومی"),
            ("manage_header_footer", "مدیریت هدر و فوتر"),
            ("manage_security_settings", "مشاهده تنظیمات امنیت و محیط"),
            ("manage_developer_credit", "مدیریت برند مجری"),
        ]

    def __str__(self):
        return "تنظیمات سایت"

    def notification_recipients(self):
        return [e.strip() for e in self.notification_emails.split(",") if e.strip()]


class FontFamily(models.Model):
    name = models.CharField("نام فونت", max_length=80, unique=True, help_text="فقط حروف لاتین، عدد، فاصله و خط تیره")
    fallback = models.CharField("فونت‌های جایگزین", max_length=200, default="Tahoma, 'Segoe UI', sans-serif")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "فونت"
        verbose_name_plural = "فونت‌ها"

    def __str__(self):
        return self.name

    def clean(self):
        if not re.fullmatch(r"[A-Za-z0-9 \-]{2,80}", self.name or ""):
            raise ValidationError({"name": "نام فونت فقط می‌تواند شامل حروف لاتین، عدد، فاصله و خط تیره باشد."})
        if not re.fullmatch(r"[A-Za-z0-9 ,'\"\-]{0,200}", self.fallback or ""):
            raise ValidationError({"fallback": "کاراکتر غیرمجاز در فونت‌های جایگزین."})

    @property
    def css_stack(self):
        return f"'{self.name}', {self.fallback}"


def font_upload_to(instance, filename):
    import os
    import uuid

    return f"fonts/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class FontFile(models.Model):
    family = models.ForeignKey(FontFamily, on_delete=models.CASCADE, related_name="files")
    weight = models.PositiveSmallIntegerField("وزن", choices=[(w, str(w)) for w in range(100, 1000, 100)], default=400)
    style = models.CharField("استایل", max_length=10, choices=[("normal", "normal"), ("italic", "italic")], default="normal")
    file = models.FileField("فایل فونت", upload_to=font_upload_to)
    format = models.CharField(max_length=10, editable=False)

    class Meta:
        verbose_name = "فایل فونت"
        verbose_name_plural = "فایل‌های فونت"
        ordering = ["weight"]
        constraints = [models.UniqueConstraint(fields=["family", "weight", "style"], name="uniq_font_weight")]

    FORMAT_SIGNATURES = {b"wOF2": "woff2", b"wOFF": "woff", b"\x00\x01\x00\x00": "truetype", b"OTTO": "opentype", b"true": "truetype"}

    @classmethod
    def detect_format(cls, uploaded):
        uploaded.seek(0)
        head = uploaded.read(4)
        uploaded.seek(0)
        return cls.FORMAT_SIGNATURES.get(head)


class ThemeSettings(SingletonModel):
    color_primary = models.CharField("رنگ اصلی (سبز زمردی)", max_length=7, default="#087F5B", validators=[hex_color])
    color_primary_dark = models.CharField("رنگ اصلی تیره", max_length=7, default="#065F46", validators=[hex_color])
    color_secondary = models.CharField("رنگ دوم (زرد زرین)", max_length=7, default="#D4A62C", validators=[hex_color])
    color_background = models.CharField("رنگ پس‌زمینه", max_length=7, default="#FFFFFF", validators=[hex_color])
    color_surface = models.CharField("رنگ کرم روشن", max_length=7, default="#FBF8F1", validators=[hex_color])
    color_muted = models.CharField("خاکستری گرم", max_length=7, default="#78716C", validators=[hex_color])
    color_text = models.CharField("رنگ متن", max_length=7, default="#1F2937", validators=[hex_color])
    font_family = models.ForeignKey(FontFamily, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="فونت اصلی", related_name="+")
    heading_font_family = models.ForeignKey(FontFamily, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="فونت تیترها", related_name="+")
    handwrite_font_family = models.ForeignKey(FontFamily, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="فونت دست‌نویس (برچسب‌ها)", related_name="+",
                                              help_text="برای برچسب‌های دست‌نویس بخش‌هایی مثل «اقلام شناور». خالی = فونت پیش‌فرض دست‌نویس.")
    base_font_size = models.PositiveSmallIntegerField("اندازه فونت پایه (px)", default=16, validators=[MinValueValidator(14), MaxValueValidator(20)])
    heading_scale = models.DecimalField("ضریب مقیاس تیترها", max_digits=3, decimal_places=2, default=1.25, validators=[MinValueValidator(1.1), MaxValueValidator(1.6)])
    border_radius = models.PositiveSmallIntegerField("شعاع گوشه‌ها (px)", default=14, validators=[MaxValueValidator(40)])
    container_width = models.PositiveSmallIntegerField("عرض کانتینر (px)", default=1280, validators=[MinValueValidator(960), MaxValueValidator(1920)])
    button_style = models.CharField("سبک دکمه‌ها", max_length=10, default="pill", choices=[("pill", "گرد کامل"), ("rounded", "گوشه گرد"), ("square", "گوشه تیز")])
    PRODUCT_CARD_STYLES = [("modern", "مدرن (تصویر ۱:۱، عنوان روی تصویر، دکمه فلش در گوشه)"), ("minimal", "مینیمال (تصویر ۱:۱ گرد، عنوان زیر تصویر)"), ("classic", "کلاسیک (کارت سفید با توضیح)")]
    product_card_style = models.CharField("سبک کارت محصول", max_length=10, default="modern", blank=True, choices=PRODUCT_CARD_STYLES)
    # Public layout theme. Only keys of apps.core.themes.THEMES are accepted; the value never becomes a path.
    site_theme = models.CharField("قالب نمایش عمومی", max_length=20, default="n3", editable=False)

    class Meta:
        verbose_name = "تنظیمات ظاهری"
        verbose_name_plural = "تنظیمات ظاهری"
        permissions = [("manage_theme", "مدیریت ظاهر سایت")]

    def __str__(self):
        return "تنظیمات ظاهری"

    PRESETS = {
        "horsheed": {"color_primary": "#087F5B", "color_primary_dark": "#065F46", "color_secondary": "#D4A62C", "color_background": "#FFFFFF",
                     "color_surface": "#FBF8F1", "color_muted": "#78716C", "color_text": "#1F2937", "border_radius": 30, "button_style": "pill"},
        "reference": {"color_primary": "#E20019", "color_primary_dark": "#C00015", "color_secondary": "#F5C93C", "color_background": "#FFFFFF",
                      "color_surface": "#FCF6E7", "color_muted": "#6B6B6B", "color_text": "#303030", "border_radius": 30, "button_style": "pill"},
    }
    PRESET_LABELS = {"horsheed": "هورشید (سبز زمردی و زرد زرین)", "reference": "طرح مرجع (قرمز و کرم)"}

    def apply_preset(self, key):
        for field, value in self.PRESETS[key].items():
            setattr(self, field, value)

    def css_variables(self):
        """Only validated values reach CSS; colors are re-checked defensively."""
        def c(v, default):
            return v if re.fullmatch(r"#[0-9A-Fa-f]{6}", v or "") else default

        body = self.font_family.css_stack if self.font_family else "'Montserrat', 'Vazirmatn', Tahoma, sans-serif"
        heading = self.heading_font_family.css_stack if self.heading_font_family else body
        handwrite = self.handwrite_font_family.css_stack if self.handwrite_font_family else f'"Shadows Into Light Two", {body}, cursive'
        radius_btn = {"pill": "999px", "rounded": f"{int(self.border_radius)}px", "square": "2px"}[self.button_style]
        return {
            "--color-primary": c(self.color_primary, "#087F5B"),
            "--color-primary-dark": c(self.color_primary_dark, "#065F46"),
            "--color-secondary": c(self.color_secondary, "#D4A62C"),
            "--color-background": c(self.color_background, "#FFFFFF"),
            "--color-surface": c(self.color_surface, "#FBF8F1"),
            "--color-muted": c(self.color_muted, "#78716C"),
            "--color-text": c(self.color_text, "#1F2937"),
            "--font-body": body,
            "--font-heading": heading,
            "--font-handwrite": handwrite,
            "--font-size-base": f"{int(self.base_font_size)}px",
            "--heading-scale": str(float(self.heading_scale)),
            "--radius": f"{int(self.border_radius)}px",
            "--radius-button": radius_btn,
            "--container": f"{int(self.container_width)}px",
        }


class SocialLink(models.Model):
    ICONS = [
        ("instagram", "Instagram"), ("telegram", "Telegram"), ("whatsapp", "WhatsApp"), ("linkedin", "LinkedIn"),
        ("youtube", "YouTube"), ("aparat", "Aparat"), ("x", "X / Twitter"), ("facebook", "Facebook"), ("eitaa", "Eitaa"), ("bale", "Bale"), ("link", "لینک عمومی"),
    ]
    name = models.CharField("نام", max_length=50)
    icon = models.CharField("آیکون", max_length=20, choices=ICONS, default="link")
    custom_icon = media_fk("آیکون سفارشی (جایگزین آیکون پیش‌فرض)")
    url = models.URLField("آدرس")
    is_active = models.BooleanField("نمایش", default=True)
    show_in_header = models.BooleanField("نمایش در هدر", default=True)
    order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "شبکه اجتماعی"
        verbose_name_plural = "شبکه‌های اجتماعی"
        ordering = ["order", "id"]

    def __str__(self):
        return self.name
