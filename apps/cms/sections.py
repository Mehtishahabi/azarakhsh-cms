"""Section Type Registry.

Each section type declares a schema (list of Field objects). Stored section content is validated
against the schema before saving; templates are chosen only from this registry, never from input.
To add a new section type: append a SectionType to REGISTRY and create its template.
"""
import re
from dataclasses import dataclass, field as dc_field

from django.core.exceptions import ValidationError

from apps.core.sanitizer import sanitize_html
from apps.core.validators import validate_link

# ---------------------------------------------------------------- field types


@dataclass
class Field:
    name: str
    label: str
    type: str = "text"  # text textarea richtext link bool int select image video media document audio slider product_category font list icon
    required: bool = False
    max_length: int = 300
    choices: list = dc_field(default_factory=list)
    default: object = None
    min: int = None
    max: int = None
    help: str = ""
    item_fields: list = dc_field(default_factory=list)  # for type=list
    max_items: int = 24

    MEDIA_TYPES = ("image", "video", "media", "document", "audio")
    REF_TYPES = ("slider", "product_category", "article_category", "font")

    def initial(self):
        if self.default is not None:
            return self.default
        return {"bool": False, "list": [], "int": None}.get(self.type, "")

    def clean(self, value, errors, prefix=""):
        key = prefix + self.name
        t = self.type
        if t == "bool":
            return value in (True, "true", "on", "1", 1)
        if t == "list":
            items = value if isinstance(value, list) else []
            if len(items) > self.max_items:
                errors[key] = f"حداکثر {self.max_items} آیتم مجاز است."
            cleaned = []
            for i, item in enumerate(items[: self.max_items]):
                if not isinstance(item, dict):
                    continue
                cleaned.append({f.name: f.clean(item.get(f.name), errors, f"{key}.{i}.") for f in self.item_fields})
            if self.required and not cleaned:
                errors[key] = "حداقل یک آیتم لازم است."
            return cleaned
        if value == "" and t == "select" and any(c[0] == "" for c in self.choices):
            return ""
        if value is None or value == "":
            if self.required:
                errors[key] = f"«{self.label}» الزامی است."
            return None if t in self.MEDIA_TYPES + self.REF_TYPES else self.initial()
        if t in self.MEDIA_TYPES + self.REF_TYPES or t == "int":
            try:
                value = int(value)
            except (TypeError, ValueError):
                errors[key] = f"مقدار «{self.label}» نامعتبر است."
                return None
            if t == "int":
                if self.min is not None and value < self.min or self.max is not None and value > self.max:
                    errors[key] = f"«{self.label}» باید بین {self.min} و {self.max} باشد."
            return value
        value = str(value)
        if t == "select" or t == "icon":
            allowed = [c[0] for c in (self.choices or ICON_CHOICES)]
            if value not in allowed:
                errors[key] = f"گزینه «{self.label}» نامعتبر است."
                return self.initial()
            return value
        if t == "richtext":
            if len(value) > 50000:
                errors[key] = "متن بیش از حد طولانی است."
            return sanitize_html(value)
        if t == "link":
            try:
                validate_link(value)
            except ValidationError as e:
                errors[key] = e.messages[0]
            return value.strip()[:500]
        if t == "code":
            # Trusted admin code (custom_code section, gated by cms.custom_code_page): stored as-is, not sanitized.
            if len(value) > 100000:
                errors[key] = f"«{self.label}» حداکثر ۱۰۰٬۰۰۰ کاراکتر است."
            return value
        limit = 3000 if t == "textarea" else self.max_length
        if len(value) > limit:
            errors[key] = f"«{self.label}» حداکثر {limit} کاراکتر است."
        return value.strip()


ICON_CHOICES = [
    ("leaf", "برگ / پایداری"), ("drop", "قطره روغن"), ("factory", "کارخانه"), ("shield", "سپر / کیفیت"),
    ("award", "نشان / گواهی"), ("flask", "آزمایشگاه"), ("truck", "حمل‌ونقل"), ("globe", "جهانی"),
    ("users", "تیم"), ("gear", "فناوری"), ("check", "تأیید"), ("star", "ستاره"), ("phone", "تلفن"),
    ("mail", "ایمیل"), ("pin", "موقعیت"), ("clock", "زمان"), ("sun", "خورشید / انرژی"), ("chart", "نمودار"),
    ("box", "بسته‌بندی"), ("heart", "سلامت"),
]
ALIGN = [("start", "راست‌چین"), ("center", "وسط‌چین"), ("end", "چپ‌چین")]
RATIO = [("16/9", "۱۶:۹"), ("4/5", "۴:۵"), ("1/1", "مربع"), ("9/16", "عمودی ۹:۱۶"), ("21/9", "سینمایی")]
COLUMNS = [("2", "۲ ستون"), ("3", "۳ ستون"), ("4", "۴ ستون")]
CARD_STYLES = [("", "پیش‌فرض سایت (تنظیمات ظاهری)"), ("modern", "مدرن"), ("minimal", "مینیمال"), ("classic", "کلاسیک")]


def F(*args, **kwargs):
    return Field(*args, **kwargs)


def heading_fields():
    return [F("eyebrow", "روتیتر", max_length=80), F("title", "عنوان", max_length=200), F("subtitle", "زیرعنوان", "textarea")]


def cta_fields(prefix="cta", label="دکمه"):
    return [F(f"{prefix}_text", f"متن {label}", max_length=60), F(f"{prefix}_link", f"لینک {label}", "link")]


def hero_text_fields():
    return heading_fields() + cta_fields() + cta_fields("cta2", "دکمه دوم") + [
        F("text_position", "موقعیت متن", "select", choices=[("start", "راست"), ("center", "وسط"), ("end", "چپ"), ("bottom-start", "پایین راست")], default="start"),
        F("overlay_opacity", "شفافیت لایه تیره (۰ تا ۹۰)", "int", default=35, min=0, max=90),
        F("height", "ارتفاع", "select", choices=[("100vh", "تمام صفحه"), ("85vh", "۸۵٪"), ("70vh", "۷۰٪"), ("560px", "۵۶۰px")], default="85vh"),
    ]


ITEM_CARD = [F("icon", "آیکون", "icon", default="leaf"), F("image", "تصویر", "image"), F("title", "عنوان", max_length=120), F("text", "متن", "textarea"), F("link", "لینک", "link"), F("link_text", "متن لینک", max_length=40)]
ITEM_MEDIA = [F("media", "رسانه", "media", required=True), F("title", "عنوان", max_length=120), F("caption", "توضیح", "textarea"), F("link", "لینک", "link")]


@dataclass
class SectionType:
    key: str
    label: str
    group: str
    template: str
    fields: list
    description: str = ""
    builder: object = None  # optional callable(data, ctx) -> extra context
    validator: object = None  # optional callable(cleaned, errors) for cross-field rules

    def clean(self, data):
        data = data if isinstance(data, dict) else {}
        errors, cleaned = {}, {}
        for f in self.fields:
            cleaned[f.name] = f.clean(data.get(f.name), errors)
        if self.validator:
            self.validator(cleaned, errors)
        if errors:
            raise ValidationError(errors)
        return cleaned

    def initial(self):
        return {f.name: f.initial() for f in self.fields}

    def media_ids(self, data):
        ids = set()
        for f in self.fields:
            v = data.get(f.name)
            if f.type in Field.MEDIA_TYPES and v:
                ids.add(v)
            elif f.type == "list":
                for item in v or []:
                    for sf in f.item_fields:
                        if sf.type in Field.MEDIA_TYPES and item.get(sf.name):
                            ids.add(item[sf.name])
        return ids


GROUP_HERO, GROUP_MEDIA, GROUP_CONTENT, GROUP_DYNAMIC = "Hero", "رسانه", "محتوا", "داده‌های پویا"

REGISTRY_LIST = [
    # -------- Hero
    SectionType("hero_image", "Hero تصویری", GROUP_HERO, "hero_media.html", [F("image", "تصویر", "image", required=True), F("mobile_image", "تصویر موبایل", "image")] + hero_text_fields()),
    SectionType("hero_video", "Hero ویدیویی", GROUP_HERO, "hero_media.html", [F("video", "ویدیو", "video", required=True), F("poster", "تصویر Poster", "image"), F("mobile_video", "ویدیوی موبایل", "video")] + hero_text_fields()),
    SectionType("hero_slider", "Hero اسلایدری", GROUP_HERO, "slider.html", [F("slider", "اسلایدر", "slider", required=True)] + heading_fields()),
    SectionType("hero_fullscreen", "Hero تمام‌صفحه", GROUP_HERO, "hero_media.html", [F("media", "تصویر یا ویدیو", "media", required=True), F("poster", "تصویر Poster", "image")] + hero_text_fields()),
    SectionType("hero_split", "Hero دوبخشی", GROUP_HERO, "hero_split.html", [F("media", "تصویر یا ویدیو", "media", required=True), F("poster", "Poster", "image"), F("body", "متن", "textarea"), F("media_side", "سمت رسانه", "select", choices=[("start", "راست"), ("end", "چپ")], default="end")] + heading_fields() + cta_fields() + cta_fields("cta2", "دکمه دوم")),
    # -------- Media
    SectionType("full_image", "تصویر تمام‌عرض", GROUP_MEDIA, "full_media.html", [F("image", "تصویر", "image", required=True), F("caption", "زیرنویس"), F("ratio", "نسبت", "select", choices=RATIO, default="21/9"), F("link", "لینک", "link")]),
    SectionType("full_video", "ویدیوی تمام‌عرض", GROUP_MEDIA, "full_media.html", [F("video", "ویدیو", "video", required=True), F("poster", "Poster", "image"), F("caption", "زیرنویس"), F("ratio", "نسبت", "select", choices=RATIO, default="16/9"), F("controls", "نمایش کنترل‌های پخش", "bool", default=True), F("autoplay", "پخش خودکار بی‌صدا", "bool")]),
    SectionType("image_gallery", "گالری تصاویر", GROUP_MEDIA, "gallery.html", heading_fields() + [F("columns", "ستون‌ها", "select", choices=COLUMNS, default="3"), F("items", "تصاویر", "list", item_fields=[F("media", "تصویر", "image", required=True), F("title", "عنوان", max_length=120), F("caption", "توضیح", "textarea")], max_items=60)]),
    SectionType("video_gallery", "گالری ویدیو", GROUP_MEDIA, "gallery.html", heading_fields() + [F("columns", "ستون‌ها", "select", choices=COLUMNS, default="3"), F("items", "ویدیوها", "list", item_fields=[F("media", "ویدیو", "video", required=True), F("poster", "Poster", "image"), F("title", "عنوان", max_length=120), F("caption", "توضیح", "textarea")], max_items=40)]),
    SectionType("image_carousel", "کاروسل تصاویر", GROUP_MEDIA, "carousel.html", heading_fields() + [F("ratio", "نسبت کارت", "select", choices=RATIO, default="4/5"), F("items", "اسلایدها", "list", item_fields=[F("media", "تصویر", "image", required=True), F("title", "عنوان", max_length=120), F("caption", "توضیح", "textarea"), F("link", "لینک", "link")])]),
    SectionType("video_carousel", "کاروسل ویدیو", GROUP_MEDIA, "carousel.html", heading_fields() + [F("ratio", "نسبت کارت", "select", choices=RATIO, default="9/16"), F("items", "ویدیوها", "list", item_fields=[F("media", "ویدیو", "video", required=True), F("poster", "Poster", "image"), F("title", "عنوان", max_length=120), F("caption", "توضیح", "textarea"), F("link", "لینک", "link")])]),
    SectionType("mixed_slider", "اسلایدر ترکیبی تصویر و ویدیو", GROUP_MEDIA, "slider.html", [F("slider", "اسلایدر", "slider", required=True)] + heading_fields()),
    SectionType("background_video", "بخش با ویدیوی پس‌زمینه", GROUP_MEDIA, "background_media.html", [F("media", "ویدیو یا تصویر پس‌زمینه", "media", required=True), F("poster", "Poster", "image"), F("mobile_media", "رسانه موبایل", "media"), F("body", "متن", "textarea"), F("overlay_opacity", "شفافیت لایه", "int", default=45, min=0, max=90)] + heading_fields() + cta_fields()),
    # -------- Content
    SectionType("text", "متن ساده", GROUP_CONTENT, "text.html", heading_fields() + [F("body", "متن", "textarea")] + cta_fields()),
    SectionType("rich_text", "متن غنی", GROUP_CONTENT, "rich_text.html", [F("title", "عنوان", max_length=200), F("body", "محتوا", "richtext", required=True), F("narrow", "عرض محدود برای خوانایی", "bool", default=True)]),
    SectionType("image_text", "تصویر + متن", GROUP_CONTENT, "media_text.html", [F("media", "تصویر", "image", required=True)] + heading_fields() + [F("body", "متن", "textarea"), F("items", "فهرست ویژگی‌ها (اختیاری)", "list", item_fields=[F("icon", "آیکون", "icon", default="check"), F("image", "تصویر کوچک", "image"), F("label", "عنوان", max_length=80)], max_items=8), F("ratio", "نسبت رسانه", "select", choices=RATIO, default="4/5")] + cta_fields()),
    SectionType("text_image", "متن + تصویر", GROUP_CONTENT, "media_text.html", [F("media", "تصویر", "image", required=True)] + heading_fields() + [F("body", "متن", "textarea"), F("items", "فهرست ویژگی‌ها (اختیاری)", "list", item_fields=[F("icon", "آیکون", "icon", default="check"), F("image", "تصویر کوچک", "image"), F("label", "عنوان", max_length=80)], max_items=8), F("ratio", "نسبت رسانه", "select", choices=RATIO, default="4/5")] + cta_fields()),
    SectionType("video_text", "ویدیو + متن", GROUP_CONTENT, "media_text.html", [F("media", "ویدیو", "video", required=True), F("poster", "Poster", "image"), F("mobile_media", "ویدیوی موبایل", "video")] + heading_fields() + [F("body", "متن", "textarea"), F("ratio", "نسبت رسانه", "select", choices=RATIO, default="16/9"), F("media_side", "سمت رسانه", "select", choices=[("start", "راست"), ("end", "چپ")], default="end")] + cta_fields()),
    SectionType("multi_column", "محتوای چندستونی", GROUP_CONTENT, "cards.html", heading_fields() + [F("columns", "ستون‌ها", "select", choices=COLUMNS, default="3"), F("items", "ستون‌ها", "list", item_fields=[F("title", "عنوان", max_length=120), F("text", "متن", "textarea"), F("link", "لینک", "link"), F("link_text", "متن لینک", max_length=40)], max_items=6)]),
    SectionType("feature_cards", "کارت‌های ویژگی", GROUP_CONTENT, "cards.html", heading_fields() + [F("columns", "ستون‌ها", "select", choices=COLUMNS, default="2"), F("card_style", "سبک کارت", "select", choices=[("media", "تصویر بزرگ با متن (مشابه بخش Initiatives مرجع)"), ("plain", "ساده")], default="media"), F("items", "کارت‌ها", "list", item_fields=ITEM_CARD)]),
    SectionType("icon_cards", "کارت‌های آیکون‌دار", GROUP_CONTENT, "cards.html", heading_fields() + [F("columns", "ستون‌ها", "select", choices=COLUMNS, default="4"), F("items", "کارت‌ها", "list", item_fields=ITEM_CARD)]),
    SectionType("statistics", "آمار و ارقام", GROUP_CONTENT, "statistics.html", heading_fields() + [F("items", "آمار", "list", help="فقط اعداد تأییدشده توسط شرکت را وارد کنید.", item_fields=[F("value", "عدد", max_length=20, required=True), F("suffix", "پسوند", max_length=20), F("label", "عنوان", max_length=80, required=True)], max_items=8)]),
    SectionType("timeline", "خط زمانی", GROUP_CONTENT, "timeline.html", heading_fields() + [F("items", "رویدادها", "list", item_fields=[F("date", "تاریخ/سال", max_length=30), F("title", "عنوان", max_length=120, required=True), F("text", "متن", "textarea"), F("image", "تصویر", "image")])]),
    SectionType("process_steps", "مراحل فرایند", GROUP_CONTENT, "steps.html", heading_fields() + [F("items", "مراحل", "list", item_fields=[F("icon", "آیکون", "icon", default="gear"), F("title", "عنوان", max_length=120, required=True), F("text", "متن", "textarea"), F("image", "تصویر", "image")], max_items=12)]),
    SectionType("cta", "فراخوان اقدام (CTA)", GROUP_CONTENT, "cta.html", heading_fields() + [F("background_media", "تصویر/ویدیو پس‌زمینه", "media"), F("poster", "Poster", "image")] + cta_fields() + cta_fields("cta2", "دکمه دوم")),
    SectionType("testimonials", "نظرات مشتریان", GROUP_CONTENT, "testimonials.html", heading_fields() + [F("items", "نظرات", "list", help="فقط نظرات واقعی و دارای اجازه انتشار.", item_fields=[F("quote", "متن نظر", "textarea", required=True), F("name", "نام", max_length=80, required=True), F("role", "سمت/شرکت", max_length=120), F("image", "تصویر", "image")])]),
    SectionType("partners", "شرکا و مشتریان", GROUP_CONTENT, "logos.html", heading_fields() + [F("items", "لوگوها", "list", item_fields=[F("media", "لوگو", "image", required=True), F("title", "نام", max_length=120), F("link", "لینک", "link")], max_items=40)]),
    SectionType("certificates", "گواهینامه‌ها", GROUP_CONTENT, "logos.html", heading_fields() + [F("items", "گواهینامه‌ها", "list", help="فقط گواهینامه‌های واقعاً دریافت‌شده.", item_fields=[F("media", "تصویر گواهی", "image", required=True), F("title", "عنوان", max_length=120, required=True), F("caption", "مرجع صادرکننده / توضیح", "textarea"), F("document", "فایل PDF", "document")], max_items=40)]),
    SectionType("faq", "سوالات متداول", GROUP_CONTENT, "faq.html", heading_fields() + [F("emit_schema", "خروجی Schema از نوع FAQPage", "bool", default=True), F("items", "سوالات", "list", item_fields=[F("question", "سوال", max_length=250, required=True), F("answer", "پاسخ", "richtext", required=True)], max_items=50)]),
    SectionType("custom_banner", "بنر ساختاریافته", GROUP_CONTENT, "banner.html", [F("media", "تصویر/ویدیو", "media"), F("poster", "Poster", "image"), F("layout", "چیدمان", "select", choices=[("overlay", "متن روی رسانه"), ("side", "کنار هم"), ("card", "کارت شناور")], default="side")] + heading_fields() + [F("body", "متن", "textarea")] + cta_fields()),
    # -------- Dynamic data
    SectionType("product_showcase", "ویترین محصولات (تب‌دار)", GROUP_DYNAMIC, "product_showcase.html", heading_fields() + [F("card_style", "سبک کارت محصول", "select", choices=CARD_STYLES, default=""), F("limit", "تعداد در هر تب", "int", default=6, min=1, max=12)] + cta_fields(label="دکمه همه محصولات"), description="تب برای هر دسته‌بندی منتشرشده؛ مشابه بخش محصولات مرجع"),
    SectionType("product_carousel", "کاروسل محصولات", GROUP_DYNAMIC, "product_carousel.html", heading_fields() + [F("category", "دسته‌بندی (اختیاری)", "product_category"), F("featured_only", "فقط محصولات ویژه", "bool"), F("card_style", "سبک کارت محصول", "select", choices=CARD_STYLES, default=""), F("limit", "تعداد", "int", default=8, min=1, max=20)] + cta_fields()),
    SectionType("latest_articles", "آخرین مقالات", GROUP_DYNAMIC, "latest_articles.html", heading_fields() + [F("category", "دسته‌بندی (اختیاری)", "article_category"), F("featured_only", "فقط مقالات ویژه", "bool"), F("layout", "چیدمان", "select", choices=[("grid", "شبکه"), ("carousel", "کاروسل")], default="carousel"), F("limit", "تعداد", "int", default=6, min=1, max=12)] + cta_fields()),
    SectionType("contact_info", "اطلاعات تماس", GROUP_DYNAMIC, "contact_info.html", heading_fields() + [F("show_map", "نمایش نقشه", "bool", default=True)]),
    SectionType("contact_form", "فرم تماس", GROUP_DYNAMIC, "contact_form.html", heading_fields() + [F("body", "متن کنار فرم", "textarea")]),
]

GROUP_N3 = "طرح مرجع (Nutella-style)"
BENTO_LAYOUTS = [("5a", "۵ کارت - بزرگ اول (مرجع)"), ("5b", "۵ کارت - بزرگ دوم"), ("4a", "۴ کارت"), ("3a", "۳ کارت ستونی"), ("2a", "۲ کارت")]
TAG_ICONS = [("", "بدون آیکون"), ("clock", "زمان"), ("difficulty", "سختی"), ("leaf", "برگ"), ("star", "ستاره")]


def n3_title():
    return F("section_title", "عنوان کوچک بخش (بالای بخش، حروف بزرگ)", max_length=80, help="عنوان تکراری پشت‌سرهم به‌طور خودکار پنهان می‌شود.")


def n3_text_align():
    return F("text_align", "چینش متن کارت", "select", default="auto",
             choices=[("auto", "پیش‌فرض (بر اساس زبان متن)"), ("right", "راست‌چین"), ("center", "وسط‌چین"), ("left", "چپ‌چین")])


def n3_cta(label="دکمه"):
    return [F("cta_text", f"متن {label}", max_length=60), F("cta_link", f"لینک {label}", "link")]


REGISTRY_LIST += [
    SectionType("key_visual", "Key Visual ویدیویی (هیرو مرجع)", GROUP_N3, "n3_key_visual.html", [
        F("title", "تیتر اصلی (H1)", max_length=120),
        F("links", "لینک‌های شیشه‌ای زیر تیتر", "list", max_items=6, item_fields=[F("label", "عنوان", max_length=40, required=True), F("link", "لینک", "link", required=True)]),
        F("videos", "ویدیوها (به‌ترتیب پخش می‌شوند)", "list", required=True, max_items=12, item_fields=[
            F("video", "ویدیو دسکتاپ", "video", required=True), F("mobile_video", "ویدیو موبایل", "video"), F("poster", "Poster", "image"), F("title", "عنوان (دسترس‌پذیری)", max_length=80)]),
        F("audio", "موسیقی پس‌زمینه (با دکمه صدا)", "audio"),
        F("show_controls", "نمایش دکمه‌های پخش/صدا", "bool", default=True),
    ], description="ویدیوی تمام‌عرض با چرخش خودکار، تیتر و لینک‌های شیشه‌ای"),
    SectionType("banner_carousel", "بنر کاروسل کارت‌دار (Initiatives)", GROUP_N3, "n3_banner_carousel.html", [
        n3_title(), F("reverse", "کارت در سمت مقابل", "bool"), n3_text_align(),
        F("items", "اسلایدها", "list", required=True, max_items=6, item_fields=[
            F("title", "عنوان", max_length=80, required=True), F("text", "متن", "textarea"), F("cta_text", "متن دکمه", max_length=40), F("cta_link", "لینک دکمه", "link"),
            F("image", "تصویر پس‌زمینه دسکتاپ", "media", required=True), F("mobile_image", "تصویر موبایل", "media")]),
    ]),
    SectionType("bento_grid", "شبکه Bento با ویدیوی حلقه‌ای (Products)", GROUP_N3, "n3_bento.html", [
        n3_title(), F("layout", "چیدمان", "select", choices=BENTO_LAYOUTS, default="5a"),
        F("items", "کارت‌ها", "list", required=True, max_items=7, item_fields=[
            F("label", "برچسب دکمه", max_length=40, required=True), F("link", "لینک", "link"), F("image", "تصویر (اگر ویدیو ندارد)", "image"),
            F("video", "ویدیو اول", "video"), F("video2", "ویدیو دوم (پخش متناوب)", "video")]),
    ]),
    SectionType("recipe_carousel", "کاروسل کارت مربعی (Recipes)", GROUP_N3, "n3_recipe_carousel.html", [
        n3_title(), F("columns", "تعداد ستون", "select", choices=[("3", "۳"), ("4", "۴")], default="3"), F("hover_text", "متن دکمه هاور", max_length=20, default="View"),
        F("items", "کارت‌ها", "list", required=True, max_items=16, item_fields=[
            F("image", "تصویر", "image", required=True), F("title", "عنوان", max_length=120, required=True), F("link", "لینک", "link"),
            F("tag1_icon", "آیکون برچسب ۱", "select", choices=TAG_ICONS, default="clock"), F("tag1", "برچسب ۱", max_length=30),
            F("tag2_icon", "آیکون برچسب ۲", "select", choices=TAG_ICONS, default="difficulty"), F("tag2", "برچسب ۲", max_length=30)]),
    ] + n3_cta("لینک پایین")),
    SectionType("banner_single", "بنر تکی با کارت سفید (Our Actions / Store)", GROUP_N3, "n3_banner_single.html", [
        n3_title(), F("align", "جایگاه کارت", "select", choices=[("start", "سمت شروع"), ("end", "سمت پایان"), ("auto", "خودکار (یک‌درمیان)")], default="start"), n3_text_align(),
        F("media", "تصویر یا ویدیو دسکتاپ", "media", required=True), F("mobile_media", "تصویر یا ویدیو موبایل", "media"), F("poster", "Poster", "image"),
        F("title", "عنوان کارت", max_length=80), F("text", "متن", "textarea")] + n3_cta()),
    SectionType("ingredients", "مواد اولیه شناور (Inside / Ingredients)", GROUP_N3, "n3_ingredients.html", [
        n3_title(), F("title", "عنوان", max_length=80), F("text", "متن", "textarea")] + n3_cta() + [
        F("items", "اقلام شناور (۴ مورد)", "list", max_items=4, item_fields=[F("image", "تصویر PNG شفاف", "image", required=True), F("label", "برچسب دست‌نویس", max_length=30),
                                                                         F("label_font", "فونت این برچسب", "font", help="خالی = فونت برچسب‌های این بخش")]),
        F("label_font", "فونت برچسب‌های دست‌نویس", "font", help="خالی = فونت دست‌نویس تنظیمات ظاهری. فونت‌ها از «تنظیمات ← فونت‌ها» اضافه می‌شوند."),
        F("decor1", "تزئین محو ۱", "image"), F("decor2", "تزئین محو ۲", "image")]),
    SectionType("text_image_n3", "متن و تصویر گرد (Heritage)", GROUP_N3, "n3_text_image.html", [
        n3_title(), F("position", "جایگاه تصویر", "select", choices=[("end", "پایان"), ("start", "شروع")], default="end"),
        F("media", "تصویر یا ویدیو", "media", required=True), F("title", "عنوان", max_length=80), F("text", "متن", "textarea")] + n3_cta()),
    SectionType("story_carousel", "کاروسل داستان‌ها (Stories)", GROUP_N3, "n3_story_carousel.html", [
        n3_title(), n3_text_align(),
        F("items", "داستان‌ها", "list", required=True, max_items=16, item_fields=[
            F("image", "تصویر عمودی", "image", required=True), F("title", "عنوان", max_length=120, required=True), F("text", "توضیح", "textarea"),
            F("link", "لینک", "link"), F("cta_text", "متن دکمه", max_length=30, default="Read more")]),
    ] + n3_cta("لینک پایین")),
]

GROUP_CUSTOM = "سفارشی (کد)"
CUSTOM_CODE_TYPES = {"custom_code"}
VAR_KINDS = [("text", "متن"), ("textarea", "متن چندخطی"), ("richtext", "HTML امن (پاک‌سازی‌شده)"), ("link", "لینک"),
             ("media", "تصویر/ویدیو (از کتابخانه)"), ("number", "عدد"), ("color", "رنگ"), ("bool", "بله/خیر")]
DATA_SOURCES = [("", "بدون داده"), ("products", "محصولات منتشرشده"), ("featured_products", "محصولات ویژه"),
                ("articles", "آخرین مقالات"), ("product_categories", "دسته‌بندی محصولات")]
VAR_KEY_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]{0,39}$")
RESERVED_VARS = {"root", "section_id", "items"}
CODE_HELP = ("متغیرها: {{ key }} (escape‌شده)، {{ key|raw }} (بدون escape). ثابت‌ها: {{ root }} = سلکتور ریشه بخش، {{ section_id }}. "
             "حلقه روی داده بک‌اند: {{#items}} … {{ title }} {{ url }} {{ image }} … {{/items}}.")


def _validate_custom_code(cleaned, errors):
    seen = set()
    for i, v in enumerate(cleaned.get("variables") or []):
        key, kind = v.get("key") or "", v.get("kind")
        if not VAR_KEY_RE.match(key) or key in RESERVED_VARS:
            errors[f"variables.{i}.key"] = "کلید باید با حرف لاتین شروع شود، فقط حروف/عدد/_ و غیررزرو (root، section_id، items) باشد."
        elif key in seen:
            errors[f"variables.{i}.key"] = "کلید تکراری است."
        seen.add(key)
        value = v.get("value") or ""
        if kind == "richtext":
            v["value"] = sanitize_html(value)
        elif kind == "link" and value:
            try:
                validate_link(value)
            except ValidationError as e:
                errors[f"variables.{i}.value"] = e.messages[0]
        elif kind == "number" and value:
            try:
                float(value)
            except ValueError:
                errors[f"variables.{i}.value"] = "عدد نامعتبر است."
        elif kind == "color" and value and not re.match(r"^(#[0-9a-fA-F]{3,8}|var\(--[a-z0-9-]+\))$", value):
            errors[f"variables.{i}.value"] = "رنگ باید HEX (مثل #1a2b3c) یا var(--name) باشد."


REGISTRY_LIST += [
    SectionType("custom_code", "بخش سفارشی (HTML / CSS / JS)", GROUP_CUSTOM, "custom_code.html", [
        F("html", "HTML", "code", required=True, help=CODE_HELP),
        F("css", "CSS", "code", help="برای محدود کردن استایل به همین بخش از {{ root }} استفاده کنید؛ مثال: {{ root }} .card { … }"),
        F("js", "JavaScript", "code", help="داخل یک تابع اجرا می‌شود: root (عنصر ریشه)، vars (متغیرها) و items (داده بک‌اند) در دسترس‌اند."),
        F("variables", "متغیرها", "list", max_items=40, item_fields=[
            F("key", "کلید (لاتین)", max_length=40, required=True), F("label", "عنوان نمایشی", max_length=80),
            F("kind", "نوع", "select", choices=VAR_KINDS, default="text"), F("value", "مقدار", "textarea"),
            F("media", "رسانه (برای نوع تصویر/ویدیو)", "media"), F("flag", "مقدار بله/خیر", "bool")]),
        F("data_source", "داده بک‌اند برای حلقه {{#items}}", "select", choices=DATA_SOURCES, default=""),
        F("data_limit", "تعداد آیتم‌های داده", "int", default=6, min=1, max=24),
        F("wrap_section", "قرار دادن در قاب استاندارد بخش (فاصله، پس‌زمینه، کانتینر)", "bool", default=True),
    ], description="کد دلخواه با متغیرهای قابل ویرایش و داده‌های بک‌اند؛ فقط برای کاربران دارای مجوز «کد سفارشی».",
        validator=_validate_custom_code),
]

# ---------------------------------------------------------------- «هورشید سینمایی» theme sections
CINE_DESIGN_TYPES = {"cine_hero", "cine_frame", "cine_split", "cine_cta", "cine_cards", "cine_models", "cine_signature"}
GROUP_CINE = "هورشید سینمایی"
FOCAL = [("center", "وسط"), ("top", "بالا"), ("bottom", "پایین"), ("right", "راست"), ("left", "چپ"),
         ("top right", "بالا راست"), ("top left", "بالا چپ"), ("bottom right", "پایین راست"), ("bottom left", "پایین چپ")]
CINE_POSITIONS = [("bottom-start", "پایین، سمت شروع"), ("bottom-center", "پایین، وسط"), ("center", "وسط صفحه"), ("start", "وسط، سمت شروع"), ("top-start", "بالا، سمت شروع")]
CINE_HEIGHTS = [("100", "تمام صفحه"), ("90", "۹۰٪ ارتفاع صفحه"), ("75", "۷۵٪ ارتفاع صفحه"), ("60", "۶۰٪ ارتفاع صفحه")]


def cine_media_fields(required=True, video_label="ویدیو یا تصویر دسکتاپ"):
    return [
        F("media", video_label, "media", required=required, help="از کتابخانه رسانه انتخاب کنید؛ ویدیو بی‌صدا و درون‌خطی پخش می‌شود."),
        F("mobile_media", "ویدیو یا تصویر موبایل (اختیاری)", "media", help="خالی = همان رسانه دسکتاپ با برش موبایل."),
        F("poster", "پوستر / تصویر جایگزین ویدیو", "image", help="در خطای ویدیو، محدودیت پخش خودکار یا حالت کاهش حرکت نمایش داده می‌شود."),
        F("mobile_poster", "تصویر موبایل (پوستر موبایل)", "image"),
        F("alt", "متن جایگزین تصویر محتوایی", max_length=200, help="خالی = تصویر تزئینی در نظر گرفته می‌شود."),
        F("overlay", "شدت پوشش تیره (۰ تا ۹۰)", "int", default=40, min=0, max=90),
        F("focal", "نقطه تمرکز رسانه (دسکتاپ)", "select", choices=FOCAL, default="center"),
        F("mobile_focal", "نقطه تمرکز رسانه (موبایل)", "select", choices=FOCAL, default="center"),
        F("autoplay", "پخش خودکار ویدیو", "bool", default=True),
        F("loop", "تکرار ویدیو", "bool", default=True),
    ]


ALIGN_CH = [("", "پیش‌فرض"), ("right", "راست"), ("center", "وسط"), ("left", "چپ")]
LINE_CH = [("", "پیش‌فرض"), ("tight", "فشرده"), ("normal", "معمولی"), ("relaxed", "باز"), ("loose", "خیلی باز")]
SPACING_CH = [("", "پیش‌فرض"), ("tight", "فشرده"), ("normal", "معمولی"), ("wide", "باز"), ("wider", "خیلی باز")]


def cine_design_fields():
    """Per-section visual controls (shown under «طراحی» in the editor). Empty = theme default."""
    return [
        F("d_radius", "بخش: گردی گوشه‌های تصاویر و کارت‌ها (px)", "int", min=0, max=80, help="خالی = پیش‌فرض قالب."),
        F("d_bg", "بخش: پس‌زمینه", "select", default="", choices=[("", "پیش‌فرض (روشن)"), ("black", "مشکی"), ("white", "سفید"), ("surface", "رنگ سطح"), ("primary", "رنگ اصلی"), ("primary_dark", "رنگ اصلی تیره")]),
        F("d_color", "بخش: رنگ کلی متن", "select", default="", choices=[("", "پیش‌فرض"), ("light", "روشن"), ("dark", "تیره"), ("primary", "رنگ اصلی"), ("secondary", "رنگ دوم")]),
        F("d_title_font", "تیتر بزرگ: فونت", "font", help="فونت‌ها از «ظاهر سایت › فونت‌ها» اضافه می‌شوند."),
        F("d_title_size", "تیتر بزرگ: اندازه در دسکتاپ (px)", "int", min=12, max=240, help="در موبایل خودکار کوچک‌تر می‌شود."),
        F("d_title_weight", "تیتر بزرگ: ضخامت", "select", default="", choices=[("", "پیش‌فرض"), ("300", "نازک"), ("400", "معمولی"), ("500", "متوسط"), ("700", "ضخیم"), ("900", "خیلی ضخیم")]),
        F("d_title_style", "تیتر بزرگ: حالت نوشتار", "select", default="", choices=[("", "پیش‌فرض"), ("normal", "معمولی"), ("italic", "مورب"), ("upper", "حروف بزرگ (لاتین)"), ("upper-italic", "حروف بزرگ و مورب")]),
        F("d_title_spacing", "تیتر بزرگ: فاصله حروف", "select", default="", choices=SPACING_CH),
        F("d_text_font", "متن‌های کوچک: فونت", "font"),
        F("d_text_size", "متن‌های کوچک: اندازه (px)", "int", min=10, max=48),
        F("d_text_style", "متن‌های کوچک: حالت نوشتار", "select", default="", choices=[("", "پیش‌فرض"), ("normal", "معمولی"), ("italic", "مورب"), ("upper", "حروف بزرگ (لاتین)")]),
        F("d_text_spacing", "متن‌های کوچک: فاصله حروف", "select", default="", choices=SPACING_CH),
        # ---- advanced title
        F("d_title_align", "تیتر بزرگ (مثل «محصولات ما»): جایگاه", "select", default="", choices=ALIGN_CH),
        F("d_title_color", "تیتر بزرگ: رنگ دلخواه (#RRGGBB)", max_length=7, help="مثال: #FFFFFF. خالی = رنگ متن بخش."),
        F("d_title_line", "تیتر بزرگ: فاصله سطرها", "select", default="", choices=LINE_CH),
        F("d_title_decoration", "تیتر بزرگ: تزئین", "select", default="", choices=[("", "بدون"), ("underline", "زیرخط"), ("overline", "روخط"), ("line-through", "خط‌خورده")]),
        F("d_title_shadow", "تیتر بزرگ: سایه", "select", default="", choices=[("", "پیش‌فرض"), ("none", "بدون سایه"), ("soft", "ملایم"), ("strong", "پررنگ"), ("glow", "درخشش")]),
        F("d_title_gap", "تیتر بزرگ: فاصله زیر آن (px)", "int", min=0, max=200),
        F("d_title_width", "تیتر بزرگ: حداکثر عرض (px)", "int", min=200, max=2000, help="برای شکستن تیتر طولانی در چند سطر."),
        # ---- advanced body text
        F("d_text_align", "متن‌های کوچک (توضیح، زیرعنوان، روتیتر): جایگاه", "select", default="", choices=ALIGN_CH, help="اگر جایگاه تیتر بزرگ خالی باشد، تیتر هم از همین پیروی می‌کند."),
        F("d_text_color", "متن‌های کوچک: رنگ دلخواه (#RRGGBB)", max_length=7),
        F("d_text_weight", "متن‌های کوچک: ضخامت", "select", default="", choices=[("", "پیش‌فرض"), ("300", "نازک"), ("400", "معمولی"), ("500", "متوسط"), ("700", "ضخیم")]),
        F("d_text_line", "متن‌های کوچک: فاصله سطرها", "select", default="", choices=LINE_CH),
        # ---- section box
        F("d_pad_top", "بخش: فاصله بالا (px)", "int", min=0, max=400),
        F("d_pad_bottom", "بخش: فاصله پایین (px)", "int", min=0, max=400),
    ]


HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _design_validator(cleaned, errors):
    for key in ("d_title_color", "d_text_color"):
        v = cleaned.get(key) or ""
        if v and not HEX_RE.match(v):
            errors[key] = "رنگ باید به شکل #RRGGBB باشد."


CTA_STYLES = [("outline", "گرد خطی (شفاف)"), ("solid", "گرد توپر سفید")]


def cine_brand_fields():
    return [F("title_image", "لوگوی تصویری عنوان (PNG/SVG شفاف، اختیاری)", "image", help="مثلاً نام مدل به خط خوشنویسی؛ اگر باشد جای تیتر متنی نمایش داده می‌شود و تیتر متنی برای دسترس‌پذیری می‌ماند."),
            F("cta_style", "سبک دکمه", "select", choices=CTA_STYLES, default="outline")]


def _cine_validator(cleaned, errors):
    for prefix in ("cta", "cta2"):
        if bool(cleaned.get(f"{prefix}_text")) != bool(cleaned.get(f"{prefix}_link")):
            errors[f"{prefix}_link"] = "متن و مقصد دکمه را با هم وارد کنید."


REGISTRY_LIST += [
    SectionType("cine_hero", "آغازین سینمایی (ویدیوی تمام‌عرض)", GROUP_CINE, "cine_hero.html",
                [F("eyebrow", "روتیتر", max_length=80), F("title", "تیتر اصلی (H1)", max_length=120, required=True), F("subtitle", "توضیح کوتاه", "textarea")]
                + cta_fields() + cta_fields("cta2", "دکمه دوم") + cine_media_fields() + cine_brand_fields()
                + [F("text_position", "محل قرارگیری متن", "select", choices=CINE_POSITIONS, default="center"),
                   F("mobile_text_position", "محل متن در موبایل", "select", choices=[("bottom", "پایین"), ("center", "وسط")], default="bottom"),
                   F("height", "ارتفاع", "select", choices=CINE_HEIGHTS, default="100")],
                description="ویدیو یا تصویر تمام‌عرض نزدیک به ارتفاع نمایشگر، تیتر درشت و حداکثر دو دکمه", validator=_cine_validator),
    SectionType("cine_frame", "قاب تصویری تمام‌عرض", GROUP_CINE, "cine_frame.html",
                heading_fields() + cta_fields() + cine_media_fields() + cine_brand_fields()
                + [F("text_position", "محل قرارگیری متن", "select", choices=CINE_POSITIONS, default="center"),
                   F("inset", "قاب با حاشیه کناری (مثل بنر مرجع)", "bool", default=True),
                   F("height", "ارتفاع", "select", choices=CINE_HEIGHTS, default="90")],
                description="قاب تمام‌عرض برای معرفی شرکت، خدمات یا پروژه‌ها", validator=_cine_validator),
    SectionType("cine_split", "متن و تصویر سینمایی", GROUP_CINE, "cine_split.html",
                heading_fields() + [F("body", "متن", "textarea")] + cta_fields() + cine_media_fields()
                + [F("media_side", "سمت رسانه", "select", choices=[("end", "چپ"), ("start", "راست")], default="end"),
                   F("ratio", "نسبت رسانه", "select", choices=[("4/5", "۴:۵"), ("1/1", "مربع"), ("16/10", "۱۶:۱۰"), ("3/4", "۳:۴")], default="4/5")],
                validator=_cine_validator),
    SectionType("cine_cta", "فراخوان تماس سینمایی", GROUP_CINE, "cine_cta.html",
                heading_fields() + cta_fields() + cta_fields("cta2", "دکمه دوم") + cine_media_fields(required=False, video_label="رسانه پس‌زمینه (اختیاری)"),
                validator=_cine_validator),
]

CINE_LINK = [F("link_text", "متن لینک", max_length=40, default="بیشتر بدانید"), F("link", "مقصد لینک", "link")]


REGISTRY_LIST += [
    SectionType("cine_cards", "کارت‌های تصویری با تیتر بزرگ", GROUP_CINE, "cine_cards.html",
                [F("title", "تیتر بخش", max_length=120), F("columns", "تعداد ستون", "select", choices=[("3", "۳"), ("2", "۲")], default="3"),
                 F("ratio", "نسبت تصویر", "select", choices=[("16/9", "۱۶:۹"), ("16/10", "۱۶:۱۰"), ("4/3", "۴:۳"), ("1/1", "مربع")], default="16/9"),
                 F("items", "کارت‌ها", "list", required=True, max_items=6, item_fields=[
                     F("media", "تصویر یا ویدیو", "media", required=True), F("poster", "پوستر ویدیو", "image"), F("alt", "متن جایگزین", max_length=200),
                     F("title", "عنوان", max_length=80, required=True), F("subtitle", "زیرعنوان", max_length=160)] + CINE_LINK)],
                description="تیتر درشت و ۲ یا ۳ کارت تصویر با لینک زیرخط‌دار"),
    SectionType("cine_models", "ویترین مدل‌ها (کارت‌های عمودی)", GROUP_CINE, "cine_models.html",
                [F("title", "تیتر بخش", max_length=120),
                 F("items", "مدل‌ها", "list", required=True, max_items=16, item_fields=[
                     F("image", "تصویر کارت (عمودی ۴:۵)", "image", required=True), F("video", "ویدیو (با هاور پخش می‌شود)", "video"),
                     F("alt", "متن جایگزین تصویر", max_length=200), F("eyebrow", "روتیتر (اختیاری)", max_length=80),
                     F("title_image", "لوگوی تصویری نام مدل (PNG شفاف، اختیاری)", "image"),
                     F("title", "نام مدل به‌صورت متن (اختیاری)", max_length=80, help="با فونت انتخابی «طراحی: فونت تیتر» نمایش داده می‌شود. اگر لوگوی تصویری بگذارید، این متن فقط برای دسترس‌پذیری است."),
                     F("link_text", "متن لینک", max_length=40), F("link", "مقصد لینک", "link")])],
                description="تصویر هر کارت با هاور، ویدیوی همان کارت را پخش می‌کند؛ متن و لوگو کاملاً اختیاری است"),
    SectionType("cine_signature", "تیتر و امضای بزرگ", GROUP_CINE, "cine_signature.html",
                [F("title", "تیتر بخش", max_length=120), F("image", "تصویر امضا/دست‌نوشته (PNG شفاف)", "image"),
                 F("text", "متن جایگزین امضا (اگر تصویر ندارد)", max_length=160), F("alt", "متن جایگزین تصویر", max_length=200), F("link", "لینک (اختیاری)", "link")]),
    SectionType("cine_notice", "کارت اطلاعیه شناور", GROUP_CINE, "cine_notice.html",
                [F("image", "تصویر کوچک", "image"), F("title", "عنوان", max_length=80, required=True), F("text", "متن", max_length=120)] + cta_fields()
                + [F("version", "نسخه (برای نمایش دوباره پس از بستن، عدد را تغییر دهید)", "int", default=1, min=1, max=999)],
                description="کارت کوچک گوشه پایین صفحه؛ بازدیدکننده می‌تواند آن را ببندد", validator=_cine_validator),
]

def _chain(a, b):
    def run(cleaned, errors):
        if a:
            a(cleaned, errors)
        b(cleaned, errors)
    return run


for _st in REGISTRY_LIST:
    if _st.key in CINE_DESIGN_TYPES:
        _st.fields = _st.fields + cine_design_fields()
        _st.validator = _chain(_st.validator, _design_validator)

REGISTRY = {s.key: s for s in REGISTRY_LIST}
SECTION_CHOICES = [(s.key, s.label) for s in REGISTRY_LIST]
VIDEO_SECTION_TYPES = {"hero_video", "full_video", "video_gallery", "video_carousel", "video_text"}


def get_section_type(key):
    try:
        return REGISTRY[key]
    except KeyError:
        raise ValidationError("نوع بخش نامعتبر است.")


def grouped_types(allow_custom_code=True):
    groups = {}
    for s in REGISTRY_LIST:
        if s.key in CUSTOM_CODE_TYPES and not allow_custom_code:
            continue
        groups.setdefault(s.group, []).append(s)
    return groups


def schema_as_json(section_type):
    """Serializable schema for the dashboard form builder."""
    def ser(f):
        d = {"name": f.name, "label": f.label, "type": f.type, "required": f.required, "help": f.help, "max_items": f.max_items}
        if f.type == "select":
            d["choices"] = f.choices
        if f.type == "icon":
            d["choices"] = ICON_CHOICES
        if f.type == "list":
            d["item_fields"] = [ser(x) for x in f.item_fields]
        return d

    return [ser(f) for f in section_type.fields]
