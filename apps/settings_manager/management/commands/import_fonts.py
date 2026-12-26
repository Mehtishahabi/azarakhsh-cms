"""Import font files from a folder into FontFamily/FontFile (e.g. handwriting fonts).

Usage: python manage.py import_fonts fonts [--fallback "Tahoma, cursive"]
"""
import re
from pathlib import Path

from django.core.cache import cache
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from apps.settings_manager.models import FontFamily, FontFile

WEIGHTS = [("black", 900), ("extrabold", 800), ("bold", 700), ("semibold", 600), ("medium", 500), ("light", 300), ("thin", 100)]


def parse_name(stem):
    stem = re.sub(r"\(.*?\)", "", stem)  # drop "(farsgraphic.com)"
    words = [w for w in re.split(r"[.\s_]+", stem) if w]
    weight = 400
    if words and words[-1].lower() in dict(WEIGHTS) | {"regular": 400}:
        weight = (dict(WEIGHTS) | {"regular": 400})[words.pop().lower()]
    name = re.sub(r"[^A-Za-z0-9 \-]", "", " ".join(words)).strip()
    return name, weight


class Command(BaseCommand):
    help = "وارد کردن فایل‌های فونت از یک پوشه به فونت‌های سایت"

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--fallback", default="Tahoma, cursive")

    def handle(self, folder, fallback, **opts):
        root = Path(folder)
        if not root.is_dir():
            raise CommandError(f"پوشه پیدا نشد: {folder}")
        for path in sorted(root.iterdir()):
            if path.suffix.lower() not in {".ttf", ".otf", ".woff", ".woff2"}:
                continue
            name, weight = parse_name(path.stem)
            if len(name) < 2:
                self.stderr.write(f"رد شد (نام نامعتبر): {path.name}")
                continue
            with path.open("rb") as fh:
                fmt = FontFile.detect_format(fh)
                if not fmt:
                    self.stderr.write(f"رد شد (فرمت نامعتبر): {path.name}")
                    continue
                fam, _ = FontFamily.objects.get_or_create(name=name, defaults={"fallback": fallback})
                fam.full_clean()
                ff = FontFile.objects.filter(family=fam, weight=weight, style="normal").first() or FontFile(family=fam, weight=weight, style="normal")
                ff.format = fmt
                ff.file.save(path.name.lower().replace(" ", "-"), File(fh), save=True)
            self.stdout.write(f"OK {name} ({weight}) <- {path.name}")
        cache.delete("theme:fonts")
