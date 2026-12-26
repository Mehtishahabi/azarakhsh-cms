"""Refresh the reference homepage content without changing its layout."""
import hashlib
from pathlib import Path
from PIL import Image
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from apps.blog.models import Article
from apps.cms.models import Page, PageRevision
from apps.core.models import Status
from apps.media_library.models import MediaAsset
from apps.media_library.services import build_image_variants
from apps.products.models import Product
from apps.navigation.models import MenuItem

class Command(BaseCommand):
    help = 'Refresh the existing homepage sections for Horshid.'

    @transaction.atomic
    def handle(self, *args, **options):
        page = Page.objects.get(kind=Page.Kind.HOME)
        sections = list(page.sections.filter(is_active=True).order_by('order', 'id'))
        expected = ['key_visual', 'banner_carousel', 'bento_grid', 'banner_single', 'ingredients', 'text_image_n3', 'banner_single', 'story_carousel']
        if [s.section_type for s in sections] != expected:
            raise CommandError('Homepage layout differs from the expected restored layout; no changes made.')
        products = {p.slug:p for p in Product.objects.live().select_related('main_image').filter(slug__in=['sunflower-oil','soybean-oil','canola-oil','soy-sunflower-oil','canola-sunflower-oil'])}
        articles = {a.slug:a for a in Article.objects.live().select_related('featured_image').filter(slug__in=['choosing-cooking-oil','sunflower-soy-canola','oil-storage','oil-label'])}
        if len(products) != 5 or len(articles) != 4 or any(not p.main_image for p in products.values()) or any(not a.featured_image for a in articles.values()):
            raise CommandError('The expected products, articles or images are missing.')
        posters=[]
        for n in range(1,4):
            path=Path(settings.BASE_DIR)/'static'/'content'/'posters'/f'hero-oil-{n}.webp'
            data=path.read_bytes(); digest=hashlib.sha256(data).hexdigest()
            asset=MediaAsset.objects.filter(kind='image',sha256=digest).first()
            if not asset:
                with Image.open(path) as im: width,height=im.size
                asset=MediaAsset(kind='image', title=f'تصویر اولیه ویدیوی روغن {n}', alt_text='تصویر ویدیوی روغن', original_name=path.name, mime_type='image/webp', size=len(data), width=width, height=height, sha256=digest)
                asset.file.save(path.name,ContentFile(data),save=False); build_image_variants(asset); asset.save()
            posters.append(asset)
        PageRevision.capture(page,None,note='پیش از اصلاح محتوای هورشید')
        sun=products['sunflower-oil']; soy=products['soybean-oil']; canola=products['canola-oil']; blend=products['soy-sunflower-oil']; blend2=products['canola-sunflower-oil']
        hero=sections[0]; hero.data['title']='هورشید تابان انرژی پایدار'
        hero.data['links']=[{'label': 'آفتابگردان', 'link': sun.category.get_absolute_url()}, {'label':'سویا','link':soy.category.get_absolute_url()}, {'label':'کلزا','link':canola.category.get_absolute_url()}, {'label':'روغن‌های ترکیبی','link':blend.category.get_absolute_url()}]
        for n,item in enumerate(hero.data.get('videos',[])[:3]): item['poster']=posters[n].pk; item['title']='روغن خوراکی هورشید'
        hero.data['audio']=None
        sections[1].data={'section_title':'آشنایی با هورشید','reverse':False,'text_align':'right','items':[
            {'title':'هورشید تابان انرژی پایدار','text':'فعال در بسته‌بندی انواع روغن‌ها و چربی‌های گیاهی و حیوانی در نیشابور؛ تأسیس آذر ۱۴۰۴.','cta_text':'درباره ما','cta_link':'/about/','image':sun.main_image_id},
            {'title':'محصولات هورشید','text':'با روغن‌های آفتابگردان، سویا، کانولا و روغن‌های ترکیبی آشنا شوید.','cta_text':'مشاهده محصولات','cta_link':'/products/','image':canola.main_image_id}]}
        sections[2].data={'section_title':'محصولات','layout':'5a','items':[{'label':p.name,'link':p.get_absolute_url(),'image':p.main_image_id} for p in (sun,soy,canola,blend,blend2)]}
        sections[3].data={'section_title':'راهنمای محصول','align':'end','media':sun.main_image_id,'title':'انتخاب آگاهانه روغن','text':'نام محصول، ترکیبات، کاربرد و شرایط نگهداری درج‌شده روی بسته را پیش از مصرف بررسی کنید.','cta_text':'راهنمای انتخاب روغن','cta_link':articles['choosing-cooking-oil'].get_absolute_url()}
        sections[4].data={'section_title':'آشنایی با روغن‌ها','title':'از دانه تا روغن خوراکی','text':'آفتابگردان، سویا و کلزا از منابع گیاهی روغن خوراکی هستند. جزئیات ترکیب هر محصول روی بسته آن درج می‌شود.','cta_text':'بیشتر بخوانید','cta_link':articles['sunflower-soy-canola'].get_absolute_url(),'items':[{'image':p.main_image_id,'label':label} for p,label in ((sun,'آفتابگردان'),(soy,'سویا'),(canola,'کلزا'),(blend,'ترکیبی'))]}
        sections[5].data={'section_title':'درباره ما','position':'start','media':canola.main_image_id,'title':'هورشید در نیشابور','text':'هورشید تابان انرژی پایدار در آذر ۱۴۰۴ تأسیس شده و در زمینه بسته‌بندی انواع روغن‌ها و چربی‌های گیاهی و حیوانی فعالیت می‌کند.','cta_text':'آشنایی با هورشید','cta_link':'/about/'}
        sections[6].data={'section_title':'ارتباط با ما','align':'start','media':blend.main_image_id,'title':'همراه شما در انتخاب محصول','text':'برای اطلاع از محصولات، موجودی و شرایط همکاری با واحد بازرگانی و ارتباط با مشتریان تماس بگیرید.','cta_text':'تماس با ما','cta_link':'/contact/'}
        sections[7].data={'section_title':'دانستنی‌های روغن خوراکی','items':[{'image':a.featured_image_id,'title':a.title,'text':a.excerpt,'link':a.get_absolute_url(),'cta_text':'مطالعه مقاله'} for a in (articles['choosing-cooking-oil'],articles['sunflower-soy-canola'],articles['oil-storage'],articles['oil-label'])],'cta_text':'همه مقالات','cta_link':'/blog/'}
        for section in sections:
            section.validate_data()
            section.save()
        # Replace known reference-demo links while keeping the existing menus and styling.
        for old_title, old_url, title, url in [
            ('Initiatives', '/products/nutella-peanut/', 'درباره هورشید', '/about/'),
            ('Recipes', '/blog/category/recipes/', '?درباره هورشید? ????', '/blog/oil-storage/'),
            ('Stories', '/blog/category/stories/', 'دانستنی‌های روغن', '/blog/')]:
            MenuItem.objects.filter(title=old_title, url=old_url, link_type='url').update(title=title, url=url)
        page.publish()
        from django.core.cache import cache
        cache.clear()
        self.stdout.write(self.style.SUCCESS('Horshid homepage content updated.'))

