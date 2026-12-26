import json
from unittest import mock

from django.core.files.base import ContentFile
from django.test import SimpleTestCase

from apps.media_library.blob_storage import VercelBlobStorage

TOKEN = "vercel_blob_rw_AbCStore123_secretpart"


class FakeResp:
    def __init__(self, body=b"", status=200, headers=None):
        self._body, self.status, self.headers = body, status, headers or {}

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class VercelBlobStorageTests(SimpleTestCase):
    def setUp(self):
        self.s = VercelBlobStorage(token=TOKEN)

    def test_url_derived_from_token_keeps_path(self):
        self.assertEqual(self.s.url("library/image/a b.png"), "https://abcstore123.public.blob.vercel-storage.com/library/image/a%20b.png")

    @mock.patch("urllib.request.urlopen")
    def test_save_puts_exact_name_without_suffix(self, urlopen):
        urlopen.return_value = FakeResp(json.dumps({"pathname": "library/x.png"}).encode())
        name = self.s._save("library/x.png", ContentFile(b"data", name="x.png"))
        req = urlopen.call_args[0][0]
        self.assertEqual(name, "library/x.png")
        self.assertEqual(req.get_method(), "PUT")
        self.assertEqual(req.full_url, "https://blob.vercel-storage.com/library/x.png")
        self.assertEqual(req.get_header("X-add-random-suffix"), "0")
        self.assertEqual(req.get_header("Authorization"), f"Bearer {TOKEN}")

    @mock.patch("urllib.request.urlopen")
    def test_exists_false_on_404(self, urlopen):
        import urllib.error

        urlopen.side_effect = urllib.error.HTTPError("u", 404, "nf", {}, None)
        self.assertFalse(self.s.exists("nope.png"))
