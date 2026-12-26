"""Create missing responsive images and optional optimized video copies."""
import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.core.files import File
from django.core.files.base import ContentFile
from django.db.models import Q
from PIL import Image
from django.core.management.base import BaseCommand, CommandError
from apps.media_library.models import MediaAsset
from apps.media_library.services import build_image_variants

class Command(BaseCommand):
    help = 'Build missing responsive image variants and, optionally, optimized video copies.'

    def add_arguments(self, parser):
        parser.add_argument('--videos', action='store_true', help='Also create H.264 video copies using ffmpeg.')
        parser.add_argument('--limit', type=int, default=0, help='Maximum assets per kind (0 means all).')

    def handle(self, *args, **options):
        images = MediaAsset.objects.filter(kind='image').exclude(mime_type='image/gif').order_by('pk')
        images = [item for item in images if not item.responsive_images]
        if options['limit']: images = images[:options['limit']]
        failures = 0
        for asset in images:
            try:
                build_image_variants(asset)
                asset.save(update_fields=['thumbnail', 'webp_file', 'responsive_images', 'updated_at'])
            except (OSError, ValueError) as exc:
                failures += 1
                self.stderr.write(f'image {asset.pk}: {exc}')
        self.stdout.write(f'{len(images) - failures} images processed; {failures} failed.')
        if not options['videos']:
            if failures: raise CommandError(f'{failures} image(s) failed; originals were preserved.')
            return
        if not shutil.which('ffmpeg'):
            raise CommandError('ffmpeg is required for video optimization.')
        videos = MediaAsset.objects.filter(kind='video').filter(Q(optimized_video='', video_optimization_checked=False) | Q(poster__isnull=True)).order_by('pk')
        if options['limit']: videos = videos[:options['limit']]
        for asset in videos:
            try:
                with tempfile.TemporaryDirectory(prefix='horshid-media-') as tmp:
                    source = Path(tmp) / ('source' + (Path(asset.file.name).suffix or '.mp4'))
                    output = Path(tmp) / 'optimized.mp4'
                    with asset.file.open('rb') as src, source.open('wb') as dst:
                        shutil.copyfileobj(src, dst, length=1024 * 1024)
                    if not asset.poster_id:
                        poster_path = Path(tmp) / 'poster.webp'
                        subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-i',str(source),
                            '-frames:v','1','-vf','scale=w=min(1280\\,iw):h=min(720\\,ih):force_original_aspect_ratio=decrease:force_divisible_by=2',
                            '-c:v','libwebp','-quality','80',str(poster_path)], check=True, timeout=120,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                        data = poster_path.read_bytes()
                        with Image.open(poster_path) as image: width, height = image.size
                        poster = MediaAsset(kind='image', title=f'Video poster {asset.pk}', alt_text=asset.alt_text or asset.title,
                            original_name='poster.webp', mime_type='image/webp', size=len(data), width=width, height=height,
                            sha256=hashlib.sha256(data).hexdigest())
                        poster.file.save('poster.webp', ContentFile(data), save=False)
                        build_image_variants(poster); poster.save()
                        asset.poster = poster
                        asset.save(update_fields=['poster','updated_at'])
                    if not asset.optimized_video and not asset.video_optimization_checked:
                        subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-i',str(source),
                            '-map','0:v:0','-map','0:a?','-vf',
                            'scale=w=min(1280\\,iw):h=min(720\\,ih):force_original_aspect_ratio=decrease:force_divisible_by=2',
                            '-c:v','libx264','-preset','medium','-crf','25','-pix_fmt','yuv420p',
                            '-c:a','aac','-b:a','96k','-movflags','+faststart',str(output)],
                            check=True, timeout=600, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                        if output.stat().st_size >= source.stat().st_size:
                            asset.video_optimization_checked = True
                            asset.save(update_fields=['video_optimization_checked','updated_at'])
                            self.stdout.write(f'video {asset.pk}: original already smaller; skipped.')
                            continue
                        with output.open('rb') as result:
                            asset.optimized_video.save(f'video-{asset.pk}.mp4',File(result),save=False)
                        asset.video_optimization_checked = True
                        asset.save(update_fields=['optimized_video','video_optimization_checked','updated_at'])
                        self.stdout.write(f'video {asset.pk}: optimized copy saved.')
            except (OSError, subprocess.SubprocessError, ValueError) as exc:
                failures += 1
                self.stderr.write(f'video {asset.pk}: optimization failed ({type(exc).__name__}).')
        if failures:
            raise CommandError(f'{failures} media item(s) failed; originals were preserved.')
