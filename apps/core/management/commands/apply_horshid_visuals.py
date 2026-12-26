"""Install the approved website imagery without replacing page layout or videos."""
import hashlib
from pathlib import Path
from PIL import Image
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from apps.blog.models import Article
from apps.cms.models import Page, PageRevision
from apps.media_library.models import MediaAsset
from apps.media_library.services import build_image_variants

ASSETS = {
 'factory-banner.webp':'تصویر بخش کارخانه', 'products-banner.webp':'بنر محصولات هورشید',
 'cooking-banner.webp':'بنر آشپزی با روغن', 'meal-banner.webp':'بنر سفره ایرانی',
 'sunflower.webp':'تصویر آفتابگردان و روغن آفتابگردان', 'soy.webp':'تصویر دانه سویا و روغن سویا',
 'canola.webp':'تصویر گل کلزا و روغن کانولا', 'soy_sunflower.webp':'تصویر روغن سویا و آفتابگردان',
 'canola_sunflower.webp':'تصویر روغن کلزا و آفتابگردان',
 'sunflower_cutout.webp':'گل و دانه آفتابگردان', 'soy_cutout.webp':'دانه و غلاف سویا',
 'canola_cutout.webp':'گل و دانه کلزا', 'blend_cutout.webp':'روغن و گیاهان روغنی',
 'article_selection.webp':'تصویر مقاله راهنمای انتخاب روغن', 'article_sources.webp':'تصویر مقاله آشنایی با منابع روغن',
 'article_storage.webp':'تصویر مقاله نگهداری روغن', 'article_label.webp':'تصویر مقاله خواندن برچسب روغن',
}

class Command(BaseCommand):
    help = 'Apply Horshid visual assets to the existing homepage sections and articles.'

    @transaction.atomic
    def handle(self, *args, **options):
        page=Page.objects.get(kind=Page.Kind.HOME)
        if page.has_unpublished_changes:
            raise CommandError('Homepage contains unpublished edits; preserve them and review before publishing.')
        sections=list(page.sections.filter(is_active=True).order_by('order','id'))
        expected=['key_visual','banner_carousel','bento_grid','banner_single','ingredients','text_image_n3','banner_single','story_carousel']
        if [s.section_type for s in sections] != expected:
            raise CommandError('Homepage layout differs from the expected layout; nothing changed.')
        if len(sections[1].data.get('items',[])) < 2 or len(sections[2].data.get('items',[])) != 5:
            raise CommandError('Homepage cards differ from the expected layout; nothing changed.')
        article_slugs=['choosing-cooking-oil','sunflower-soy-canola','oil-storage','oil-label']
        articles={a.slug:a for a in Article.objects.filter(slug__in=article_slugs)}
        if len(articles)!=4:
            raise CommandError('Expected articles are missing; nothing changed.')
        assets={}
        root=Path(settings.BASE_DIR)/'static'/'content'/'visuals'
        missing=[name for name in ASSETS if not (root/name).is_file()]
        if missing: raise CommandError('Missing images: ' + ', '.join(missing))
        for name,title in ASSETS.items():
            path=root/name
            if not path.is_file(): raise CommandError(f'Missing image: {name}')
            data=path.read_bytes(); digest=hashlib.sha256(data).hexdigest()
            asset=MediaAsset.objects.filter(kind='image',sha256=digest).first()
            if not asset:
                with Image.open(path) as im: width,height=im.size; mime=Image.MIME[im.format]
                asset=MediaAsset(kind='image',title=title,alt_text=title,original_name=name,mime_type=mime,size=len(data),width=width,height=height,sha256=digest)
                asset.file.save(name,ContentFile(data),save=False); build_image_variants(asset); asset.save()
            assets[name]=asset
        PageRevision.capture(page,None,note='پیش از تغییر تصاویر بخش‌ها')
        sections[1].data['items'][0]['image']=assets['factory-banner.webp'].pk
        sections[1].data['items'][1]['image']=assets['products-banner.webp'].pk
        for item,name in zip(sections[2].data['items'],['sunflower.webp','soy.webp','canola.webp','soy_sunflower.webp','canola_sunflower.webp']): item['image']=assets[name].pk
        sections[3].data['media']=assets['cooking-banner.webp'].pk
        sections[3].data['mobile_media']=assets['article_selection.webp'].pk
        sections[3].data['align']='start'
        ingredients=sections[4].data.get('items',[])
        if len(ingredients)!=4: raise CommandError('Ingredient layout differs; nothing changed.')
        for item,name in zip(ingredients,['sunflower_cutout.webp','soy_cutout.webp','canola_cutout.webp','blend_cutout.webp']): item['image']=assets[name].pk
        sections[5].data['media']=assets['factory-banner.webp'].pk
        sections[6].data['media']=assets['meal-banner.webp'].pk
        sections[6].data['mobile_media']=assets['article_sources.webp'].pk
        article_images=dict(zip(article_slugs,['article_selection.webp','article_sources.webp','article_storage.webp','article_label.webp']))
        for slug,name in article_images.items():
            article=articles[slug]; article.featured_image=assets[name]; article.save(update_fields=['featured_image','updated_at'])
        for item in sections[7].data.get('items',[]):
            slug=(item.get('link') or '').strip('/').split('/')[-1]
            if slug in article_images: item['image']=assets[article_images[slug]].pk
        for section in sections[1:]: section.validate_data(); section.save()
        page.publish()
        from django.core.cache import cache
        cache.clear()
        self.stdout.write(self.style.SUCCESS('Horshid visuals applied.'))

