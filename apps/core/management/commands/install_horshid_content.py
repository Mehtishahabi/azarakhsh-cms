"""Install the approved company information and catalogue deliberately."""
import hashlib
from pathlib import Path
from PIL import Image
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.blog.models import Article, ArticleCategory
from apps.cms.models import Page, PageSection, PageRevision
from apps.core.models import Status
from apps.media_library.models import MediaAsset
from apps.media_library.services import build_image_variants
from apps.products.models import Product, ProductCategory, ProductMedia
from apps.settings_manager.models import SiteSettings

PRODUCTS = [
 ("sunflower-oil", "روغن آفتابگردان", "sunflower", 1, "آفتابگردان"),
 ("canola-oil", "روغن کانولا خوراکی", "canola", 2, "کلزا (کانولا)"),
 ("soy-sunflower-oil", "روغن مایع سویا و آفتابگردان", "blends", 3, "سویا و آفتابگردان"),
 ("soybean-oil", "روغن مایع سویا", "soy", 5, "سویا"),
 ("canola-sunflower-oil", "روغن مایع کلزا و آفتابگردان", "blends", 6, "کلزا و آفتابگردان"),
]
CATEGORIES = [("sunflower", "روغن آفتابگردان", 1), ("soy", "روغن سویا", 5), ("canola", "روغن کلزا", 2), ("blends", "روغن‌های ترکیبی", 3)]
ARTICLES = [
 ("choosing-cooking-oil", "راهنمای انتخاب روغن خوراکی", 1, "انتخاب روغن به نوع مصرف، برچسب محصول و شرایط نگهداری بستگی دارد.", "<h2>از برچسب شروع کنید</h2><p>نام روغن، ترکیبات، تاریخ مصرف و توصیه‌های درج‌شده روی بسته را بخوانید. روغن‌های ترکیبی از بیش از یک منبع گیاهی تهیه می‌شوند و نسبت ترکیبات را باید از برچسب همان محصول بررسی کرد.</p><h2>روغن متناسب با کاربرد</h2><p>برای سالاد و آشپزی روزمره از روغنی استفاده کنید که تولیدکننده برای آن کاربرد معرفی کرده است. برای سرخ‌کردن، تنها روغنی را انتخاب کنید که روی بسته برای این منظور مناسب اعلام شده باشد.</p><h2>نگهداری درست</h2><p>در ظرف را پس از مصرف ببندید و روغن را دور از نور مستقیم، گرما و رطوبت نگه دارید. از مصرف روغن با بو یا ظاهر غیرعادی خودداری کنید.</p>"),
 ("sunflower-soy-canola", "آشنایی با روغن آفتابگردان، سویا و کلزا", 2, "منبع گیاهی و نوع فرآوری از نکات مهم در شناخت روغن‌ها هستند.", "<h2>منابع گیاهی</h2><p>روغن آفتابگردان از دانه آفتابگردان، روغن سویا از دانه سویا و روغن کلزا از دانه کلزا به دست می‌آید. ویژگی‌های محصول نهایی به مواد اولیه و فرآوری آن وابسته است.</p><h2>روغن‌های ترکیبی</h2><p>در روغن ترکیبی از چند روغن استفاده می‌شود. برای اطلاع از ترکیب دقیق، مقدار هر جزء و موارد مصرف به اطلاعات روی بسته مراجعه کنید.</p><h2>مصرف متعادل</h2><p>روغن بخشی از برنامه غذایی است؛ مقدار مصرف و تنوع غذایی اهمیت دارد. درباره نیازهای تغذیه‌ای خاص با متخصص تغذیه مشورت کنید.</p>"),
 ("oil-storage", "روش صحیح نگهداری روغن خوراکی", 5, "نور، گرما و تماس طولانی با هوا می‌توانند بر کیفیت روغن اثر بگذارند.", "<h2>محل مناسب</h2><p>ظرف روغن را در محیطی خشک و خنک و به دور از تابش مستقیم خورشید و منابع گرما قرار دهید. دستور نگهداری روی بسته اولویت دارد.</p><h2>پس از باز کردن</h2><p>پس از هر بار مصرف در ظرف را محکم ببندید و از ورود آب و مواد غذایی به آن جلوگیری کنید. تاریخ مصرف و وضعیت ظاهری محصول را بررسی کنید.</p><h2>هنگام آشپزی</h2><p>از حرارت دادن بیش از حد و دود کردن روغن جلوگیری کنید و برای کاربردهای دمای بالا محصول مناسب همان کاربرد را برگزینید.</p>"),
 ("oil-label", "چگونه برچسب روغن خوراکی را بخوانیم؟", 6, "برچسب بسته‌بندی اطلاعات لازم برای انتخاب و نگهداری محصول را در اختیار مصرف‌کننده می‌گذارد.", "<h2>نام و ترکیبات</h2><p>نام فرآورده و فهرست مواد تشکیل‌دهنده را بررسی کنید. در محصول ترکیبی، جزئیات دقیق ترکیب را از برچسب همان بسته بخوانید.</p><h2>تاریخ و شرایط نگهداری</h2><p>تاریخ تولید و انقضا، شرایط نگهداری و کاربرد پیشنهادی را پیش از خرید و مصرف کنترل کنید.</p><h2>اطلاعات تماس</h2><p>برای پرسش درباره مشخصات، بسته‌بندی و موجودی محصولات هورشید با واحد بازرگانی و ارتباط با مشتریان تماس بگیرید.</p>")]

class Command(BaseCommand):
    help = "Install requested Horshid catalogue and company information."
    @transaction.atomic
    def handle(self, *args, **kwargs):
        images = {}
        for n in range(1, 7):
            path = Path(settings.BASE_DIR) / "static" / "content" / "products" / f"oil-{n}.webp"
            data = path.read_bytes(); digest = hashlib.sha256(data).hexdigest()
            asset = MediaAsset.objects.filter(sha256=digest, kind="image").first()
            if not asset:
                with Image.open(path) as im: width, height = im.size
                asset = MediaAsset(kind="image", title=f"تصویر محصول هورشید {n}", alt_text="روغن خوراکی هورشید", original_name=path.name, mime_type="image/webp", size=len(data), width=width, height=height, sha256=digest)
                asset.file.save(path.name, ContentFile(data), save=False); build_image_variants(asset); asset.save()
            else:
                asset.title=f"تصویر محصول هورشید {n}"; asset.alt_text="روغن خوراکی هورشید"; asset.save()
            images[n] = asset
        site = SiteSettings.load()
        site.site_name_fa = site.legal_name = "هورشید تابان انرژی پایدار"
        site.tagline = "بسته‌بندی انواع روغن‌ها و چربی‌های گیاهی و حیوانی"
        site.about = site.footer_about = "هورشید تابان انرژی پایدار، تأسیس آذر ۱۴۰۴، فعال در بسته‌بندی انواع روغن‌ها و چربی‌های گیاهی و حیوانی در نیشابور است. شماره ثبت: ۶۲۶۸."
        site.phone = "09150784811"
        site.factory_address = "استان خراسان رضوی، نیشابور، قبل از پلیس راه مشهد نیشابور، روبه‌روی روستای عباس‌آباد، جنب چاپ و نشر سخنور، پلاک ۴۵، کد پستی ۹۳۱۵۱۶۹۱۷۰"
        site.enable_blog = True; site.save()
        cats = {}
        for slug, name, image in CATEGORIES:
            cats[slug], _ = ProductCategory.objects.update_or_create(slug=slug, defaults={"name": name, "image": images[image], "is_active": True})
        for order, (slug, name, category, image, ingredient) in enumerate(PRODUCTS):
            obj, created = Product.objects.update_or_create(slug=slug, defaults={"name": name, "category": cats[category], "main_image": images[image], "status": Status.PUBLISHED, "order": order, "is_featured": True, "short_description": f"روغن خوراکی {ingredient}؛ برای اطلاع از مشخصات و موارد مصرف به برچسب محصول مراجعه کنید.", "description": f"<p>{name} از محصولات معرفی‌شده هورشید تابان انرژی پایدار است. اطلاعات دقیق ترکیبات، حجم بسته‌بندی، تاریخ مصرف و شرایط نگهداری روی بسته درج می‌شود.</p><p>برای استعلام موجودی و جزئیات سفارش با واحد بازرگانی تماس بگیرید.</p>", "applications": "<p>کاربرد محصول را مطابق راهنمای درج‌شده روی بسته انتخاب کنید. برای سرخ‌کردن فقط از محصولی استفاده کنید که برای آن کاربرد معرفی شده باشد.</p>", "benefits": "<p>در بسته اصلی، دور از نور مستقیم و گرما نگهداری شود و پس از مصرف در آن بسته شود.</p>"})
            if slug == "soy-sunflower-oil": ProductMedia.objects.get_or_create(product=obj, media=images[4])
        acat, _ = ArticleCategory.objects.update_or_create(slug="oil-guide", defaults={"name": "راهنمای روغن خوراکی"})
        for slug, title, image, excerpt, body in ARTICLES:
            Article.objects.update_or_create(slug=slug, defaults={"title": title, "excerpt": excerpt, "body": body, "featured_image": images[image], "category": acat, "status": Status.PUBLISHED})
        Product.objects.filter(slug__in=["sample-full-product", "nutella-classic", "nutella-peanut", "ice-cream-cones", "nutella-ice-cream", "nutella-and-go-pretzel", "nutella-and-go-breadsticks", "nutella-biscuits", "nutella-b-ready"]).update(status=Status.DRAFT)
        Article.objects.filter(slug__in=["out-of-this-world", "nutella-brownies", "what-world-would-it-be-without-nutella", "nutella-mug-cake", "nutella-bread", "nutella-and-bread", "nutella-no-bake-cheesecake", "iconic-at-the-center-growing-all-around", "nutella-cream-puffs"]).update(status=Status.DRAFT)
        ProductCategory.objects.filter(slug__in=["Sunflower", "Soybean-Oil", "Canola-Oil", "Corn-Oil"]).update(is_active=False)
        home = Page.objects.filter(kind=Page.Kind.HOME).first()
        if home and home.sections.filter(admin_name__startswith="[DEMO]", is_active=True).exists():
            PageRevision.capture(home, None, note="پیش از جایگزینی محتوای نمایشی")
            home.sections.filter(admin_name__startswith="[DEMO]").update(is_active=False)
            PageSection.objects.create(page=home, section_type="hero_image", admin_name="معرفی هورشید", order=1, animation="none", data={"image": images[1].pk, "title": "هورشید تابان انرژی پایدار", "subtitle": "بسته‌بندی روغن‌ها و چربی‌های گیاهی و حیوانی", "cta_text": "مشاهده محصولات", "cta_link": "/products/"})
            PageSection.objects.create(page=home, section_type="bento_grid", admin_name="محصولات هورشید", order=2, animation="none", data={"section_title": "محصولات هورشید", "layout": "5a", "items": [{"label": name, "link": "/products/category/" + slug + "/", "image": images[image].pk} for slug, name, image in CATEGORIES]})
            PageSection.objects.create(page=home, section_type="latest_articles", admin_name="مقالات", order=3, animation="none", data={"title": "دانستنی‌های روغن خوراکی", "layout": "grid", "limit": 4, "cta_text": "همه مقالات", "cta_link": "/blog/"})
            home.publish()
        about = Page.objects.filter(system_key="about").first()
        if about and about.status != Status.PUBLISHED:
            about.sections.update(is_active=False)
            PageSection.objects.create(page=about, section_type="rich_text", admin_name="معرفی شرکت", order=1, data={"title": "درباره هورشید", "body": "<p>هورشید تابان انرژی پایدار در آذر ۱۴۰۴ تأسیس شده و در زمینه بسته‌بندی انواع روغن‌ها و چربی‌های گیاهی و حیوانی فعالیت می‌کند.</p><p>شماره ثبت شرکت ۶۲۶۸ است. کارخانه در نیشابور، استان خراسان رضوی قرار دارد.</p><p>برای اطلاعات محصولات و همکاری با واحد بازرگانی و ارتباط با مشتریان به شماره ۰۹۱۵۰۷۸۴۸۱۱ تماس بگیرید.</p>", "narrow": True})
            about.publish()
        from django.core.cache import cache
        cache.clear()
        self.stdout.write(self.style.SUCCESS("Horshid catalogue and company content installed."))

