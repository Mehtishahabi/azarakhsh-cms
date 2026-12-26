import gzip

from django.test import TestCase, override_settings

from .helpers import init_site


@override_settings(ALLOWED_HOSTS=["testserver"])
class PageCompressionTests(TestCase):
    def test_homepage_is_compressed_for_supported_clients(self):
        init_site()
        response = self.client.get("/", HTTP_ACCEPT_ENCODING="gzip")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Encoding"], "gzip")
        html = gzip.decompress(response.content)
        self.assertIn(b"<html", html)
        self.assertLess(len(response.content), len(html))
