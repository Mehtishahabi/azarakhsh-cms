import io
import time

from django.contrib.auth.models import Group
from django.core import signing
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from PIL import Image

from apps.accounts.models import User

PASSWORD = "Str0ng-Pass-For-Tests!"


def init_site():
    call_command("init_site", stdout=io.StringIO())


def make_user(username, role=None, superuser=False):
    user = User.objects.create_user(username=username, password=PASSWORD, email=f"{username}@example.com", is_staff=True, is_superuser=superuser)
    if role:
        user.groups.add(Group.objects.get(name=role))
    return user


def png_file(name="photo.png", size=(64, 48), color=(8, 127, 91)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


def mp4_file(name="clip.mp4"):
    # Minimal ISO-BMFF header: size + 'ftyp' + brand — enough for content sniffing.
    data = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 64
    return SimpleUploadedFile(name, data, content_type="video/mp4")


def form_token(age=10):
    """A valid anti-spam timestamp token as if the form was rendered `age` seconds ago."""
    return signing.dumps(int(time.time()) - age, salt="form-ts")
