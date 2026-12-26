import io
import tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from apps.core.templatetags.fa import picture
from apps.dashboard.views.media import store_upload
from apps.media_library.models import MediaAsset

class ResponsiveMediaTests(TestCase):
    def test_image_upload_creates_responsive_webp_and_markup(self):
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            buf=io.BytesIO()
            Image.new('RGB',(1600,900),'#c3a743').save(buf,'PNG')
            asset,_=store_upload(SimpleUploadedFile('sample.png',buf.getvalue(),content_type='image/png'),None)
            self.assertEqual([x['width'] for x in asset.responsive_images],[480,800,1280,1600])
            for item in asset.responsive_images:
                with Image.open(Path(tmp)/item['name']) as im:
                    self.assertEqual(im.format,'WEBP')
                    self.assertEqual(im.width,item['width'])
            html=str(picture(asset,sizes='(min-width: 800px) 50vw, 100vw'))
            self.assertIn('srcset=',html)
            self.assertIn('loading="lazy"',html)
            self.assertIn('width="1600"',html)
            self.assertIn('height="900"',html)

    def test_video_uses_optimized_copy_when_available(self):
        asset=MediaAsset(kind='video',file='original.mp4',optimized_video='optimized.mp4')
        self.assertTrue(asset.playback_url.endswith('/optimized.mp4'))
        asset.optimized_video=''
        self.assertTrue(asset.playback_url.endswith('/original.mp4'))
    def test_video_optimization_preserves_original_and_creates_poster(self):
        from django.core.files.base import ContentFile
        from django.core.management import call_command
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            asset=MediaAsset(kind='video', title='oil', mime_type='video/mp4', size=1000, sha256='a'*64)
            asset.file.save('oil.mp4',ContentFile(b'original'*150),save=True)
            def ffmpeg(command, **kwargs):
                output=Path(command[-1])
                if output.suffix == '.webp':
                    Image.new('RGB',(64,36),'green').save(output,'WEBP')
                else:
                    output.write_bytes(b'optimized')
            with patch('apps.media_library.management.commands.optimize_media.shutil.which',return_value='ffmpeg'), patch('apps.media_library.management.commands.optimize_media.subprocess.run',side_effect=ffmpeg):
                call_command('optimize_media',videos=True,verbosity=0,stdout=io.StringIO())
            asset.refresh_from_db()
            self.assertTrue(asset.poster_id)
            self.assertTrue(asset.optimized_video)
            with asset.file.open('rb') as original:
                self.assertEqual(original.read(),b'original'*150)
            with asset.optimized_video.open('rb') as converted:
                self.assertEqual(converted.read(),b'optimized')

    def test_palette_transparency_survives_conversion(self):
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            buf=io.BytesIO()
            image=Image.new('P',(32,32),0)
            image.putpalette([0,0,0,255,255,255]+[0]*762)
            image.info['transparency']=0
            image.save(buf,'PNG',transparency=0)
            asset,_=store_upload(SimpleUploadedFile('transparent.png',buf.getvalue(),content_type='image/png'),None)
            with Image.open(Path(tmp)/asset.responsive_images[0]['name']) as result:
                self.assertEqual(result.convert('RGBA').getpixel((0,0))[3],0)
