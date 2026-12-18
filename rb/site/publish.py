"""Publishers. LocalPublisher writes a folder; FirebasePublisher releases the whole site
as one Firebase Hosting version through the REST API (WEB-13), so visitors never see
a mix of old and new pages."""
from __future__ import annotations

import gzip
import hashlib
import shutil
from pathlib import Path

from rb.common.config import Settings
from rb.site.render import Site

HOSTING_CONFIG = {
    "cleanUrls": False,
    "trailingSlashBehavior": "ADD",
    "rewrites": [{"glob": "/admin{,/**}", "run": {"serviceId": "rb-admin", "region": "us-central1"}},
                 {"glob": "/ask/api{,/**}", "run": {"serviceId": "rb-admin", "region": "us-central1"}},
                 {"glob": "/alerts/api{,/**}", "run": {"serviceId": "rb-admin", "region": "us-central1"}}],
    "headers": [
        {"glob": "**", "headers": {
            # Public pages load only their own files. The extra hosts are for the /admin sign-in only.
            "Content-Security-Policy": "default-src 'self'; script-src 'self' https://www.gstatic.com https://apis.google.com; "
                                       "style-src 'self' 'unsafe-inline'; img-src 'self' data: https://*.googleusercontent.com; "
                                       "connect-src 'self' https://*.googleapis.com; frame-src https://*.firebaseapp.com https://accounts.google.com; "
                                       "frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "interest-cohort=()", "X-Frame-Options": "DENY",
            "Strict-Transport-Security": "max-age=31536000"}},
        {"glob": "/static/**", "headers": {"Cache-Control": "public, max-age=31536000, immutable"}},
        {"glob": "**/*.html", "headers": {"Cache-Control": "public, max-age=300"}},
    ],
}


class LocalPublisher:
    def __init__(self, out: str | Path):
        self.out = Path(out)

    def publish(self, site: Site) -> str:
        tmp = self.out.with_name(self.out.name + ".tmp")
        if tmp.exists():
            shutil.rmtree(tmp)
        for path, data in site.files.items():
            p = tmp / path.lstrip("/")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        if self.out.exists():
            shutil.rmtree(self.out)
        tmp.rename(self.out)
        return str(self.out)


class FirebasePublisher:
    API = "https://firebasehosting.googleapis.com/v1beta1"

    def __init__(self, settings: Settings):
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform",
                                               "https://www.googleapis.com/auth/firebase"])
        self.http = AuthorizedSession(creds)
        self.site = settings.hosting_site or settings.project
        self.project = settings.project

    def _ok(self, r):
        if r.status_code >= 300:
            raise RuntimeError(f"Firebase Hosting API {r.status_code}: {r.text[:500]}")
        return r.json() if r.content else {}

    def publish(self, site: Site) -> str:
        h = {"x-goog-user-project": self.project}
        v = self._ok(self.http.post(f"{self.API}/sites/{self.site}/versions", json={"config": HOSTING_CONFIG},
                                    headers=h))
        name = v["name"]
        blobs, manifest = {}, {}
        for path, data in site.files.items():
            gz = gzip.compress(data, mtime=0)
            digest = hashlib.sha256(gz).hexdigest()
            blobs[digest] = gz
            manifest[path] = digest
        res = self._ok(self.http.post(f"{self.API}/{name}:populateFiles", json={"files": manifest}, headers=h))
        upload_url = res.get("uploadUrl")
        from concurrent.futures import ThreadPoolExecutor

        def up(digest):
            self._ok(self.http.post(f"{upload_url}/{digest}", data=blobs[digest],
                                    headers={**h, "Content-Type": "application/octet-stream"}))
        with ThreadPoolExecutor(max_workers=16) as pool:  # unchanged files are skipped by Hosting
            list(pool.map(up, res.get("uploadRequiredHashes", [])))
        self._ok(self.http.patch(f"{self.API}/{name}?update_mask=status", json={"status": "FINALIZED"}, headers=h))
        self._ok(self.http.post(f"{self.API}/sites/{self.site}/releases?versionName={name}",
                                json={"message": "RuralBench data refresh"}, headers=h))
        return name
