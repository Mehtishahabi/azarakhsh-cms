"""Django Storage backed by Vercel Blob (public store), using only the standard library.

Enable with:  MEDIA_STORAGE_BACKEND=apps.media_library.blob_storage.VercelBlobStorage
              BLOB_READ_WRITE_TOKEN=vercel_blob_rw_<storeId>_<secret>   (added by Vercel when the store is connected)
Optional:     BLOB_BASE_URL=https://<storeId>.public.blob.vercel-storage.com   (derived from the token if empty)

Files keep the exact names Django gives them (no random suffix), so the stored pathname equals FileField.name
and a local media/ tree can be uploaded 1:1 without touching the database.
"""
import json
import time
import uuid
import mimetypes
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible

API = "https://blob.vercel-storage.com"
API_VERSION = "7"
TIMEOUT = 120


@deconstructible
class VercelBlobStorage(Storage):
    def __init__(self, token=None, base_url=None):
        self.token = token or getattr(settings, "BLOB_READ_WRITE_TOKEN", "")
        if not self.token:
            raise ImproperlyConfigured("BLOB_READ_WRITE_TOKEN is not set.")
        base = base_url or getattr(settings, "BLOB_BASE_URL", "")
        if not base:
            parts = self.token.split("_")  # vercel_blob_rw_<storeId>_<secret>
            if len(parts) < 5:
                raise ImproperlyConfigured("Cannot derive the Blob store URL; set BLOB_BASE_URL.")
            base = f"https://{parts[3].lower()}.public.blob.vercel-storage.com"
        self.base_url = base.rstrip("/") + "/"
        self._recent = {}  # name -> bytes saved by this process (new blobs are not readable at once)

    # ------------------------------------------------------------------ helpers
    def _headers(self, extra=None):
        h = {"authorization": f"Bearer {self.token}", "x-api-version": API_VERSION}
        h.update(extra or {})
        return h

    @staticmethod
    def _clean(name):
        return str(name).replace("\\", "/").lstrip("/")

    def _fresh(self, name):
        # A HEAD made before upload leaves a cached 404 at the CDN edge; a unique query string skips it.
        return f"{self.url(name)}?_={uuid.uuid4().hex}"

    def _request(self, method, url, data=None, headers=None):
        req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
        return urllib.request.urlopen(req, timeout=TIMEOUT)

    # ------------------------------------------------------------------ Storage API
    def _save(self, name, content):
        name = self._clean(name)
        if hasattr(content, "seek"):
            content.seek(0)
        body = content.read()
        if isinstance(body, str):
            body = body.encode("utf-8")
        ctype = getattr(content, "content_type", None) or mimetypes.guess_type(name)[0] or "application/octet-stream"
        headers = self._headers({
            "x-add-random-suffix": "0", "x-allow-overwrite": "1", "x-content-type": ctype,
            "x-cache-control-max-age": "31536000", "content-length": str(len(body)),
        })
        with self._request("PUT", f"{API}/{urllib.parse.quote(name)}", data=body, headers=headers) as resp:
            info = json.loads(resp.read() or b"{}")
        saved = info.get("pathname") or name
        if len(body) <= 64 * 1024 * 1024:
            self._recent = {saved: body}
        return saved

    def _open(self, name, mode="rb"):
        name = self._clean(name)
        if name in self._recent:
            return ContentFile(self._recent[name], name=name)
        for attempt in range(4):
            try:
                with self._request("GET", self._fresh(name)) as resp:
                    return ContentFile(resp.read(), name=name)
            except urllib.error.HTTPError as e:
                if e.code != 404 or attempt == 3:
                    raise
                time.sleep(2 ** attempt)

    def url(self, name):
        return self.base_url + urllib.parse.quote(self._clean(name))

    def exists(self, name):
        try:
            with self._request("HEAD", self._fresh(name)) as resp:
                return resp.status == 200
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            raise

    def delete(self, name):
        if not name:
            return
        body = json.dumps({"urls": [self.url(name)]}).encode()
        with self._request("POST", f"{API}/delete", data=body, headers=self._headers({"content-type": "application/json"})):
            pass

    def size(self, name):
        with self._request("HEAD", self._fresh(name)) as resp:
            return int(resp.headers.get("content-length") or 0)

    def path(self, name):
        raise NotImplementedError("Vercel Blob files have no local path.")
