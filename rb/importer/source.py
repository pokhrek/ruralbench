"""CMS Provider Data Catalog access. Download URLs change every release, so they are
read from the catalog on every run and never stored in code."""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from pathlib import Path

import requests

from rb.common.config import Settings


@dataclass
class SourceMeta:
    dataset_id: str
    title: str
    modified: str | None
    released: str | None
    download_url: str


class Source:
    def __init__(self, settings: Settings):
        self.s = settings
        self.http = requests.Session()
        self.http.headers["User-Agent"] = settings.user_agent

    def _get(self, url: str, **kw) -> requests.Response:
        last = None
        for attempt in range(3):  # three tries with backoff
            try:
                r = self.http.get(url, timeout=kw.pop("timeout", 120), **kw)
                r.raise_for_status()
                return r
            except requests.RequestException as e:
                last = e
                time.sleep(2 ** attempt * 2)
        raise RuntimeError(f"Download failed after 3 attempts: {url}: {last}")

    _catalog: list | None = None

    def metadata_for(self, cfg) -> SourceMeta:
        if cfg.source == "datajson":
            return self.datajson_metadata(cfg)
        return self.metadata(cfg.dataset_id)

    def datajson_metadata(self, cfg) -> SourceMeta:
        """data.cms.gov publishes one entry per data year; take the latest year's CSV."""
        if self._catalog is None:
            base = self.s.source_base.split("/provider-data")[0]
            self._catalog = self._get(f"{base}/data.json", timeout=300).json()["dataset"]
        found = []
        for x in self._catalog:
            if x.get("title", "").split(" : ")[0].strip() != cfg.source_title:
                continue
            for di in x.get("distribution", []):
                if di.get("format") != "CSV" and di.get("mediaType") != "text/csv":
                    continue
                start = ((di.get("temporal") or [{}])[0] or {}).get("startDate") or ""
                found.append((start, di))
        found.sort(key=lambda t: t[0], reverse=True)
        if len(found) <= cfg.year_offset:
            raise RuntimeError(f"No CSV found in the data.cms.gov catalog for {cfg.source_title!r}")
        start, di = found[cfg.year_offset]
        return SourceMeta(cfg.dataset_id, f"{cfg.source_title} ({start[:4]})", di.get("modified"),
                          di.get("modified"), di["downloadURL"])

    def metadata(self, dataset_id: str) -> SourceMeta:
        d = self._get(f"{self.s.source_base}/metastore/schemas/dataset/items/{dataset_id}").json()
        dist = d.get("distribution") or [{}]
        url = next((x.get("downloadURL") for x in dist if x.get("downloadURL")), "")
        return SourceMeta(dataset_id, d.get("title", ""), d.get("modified"), d.get("released"), url)

    def download(self, meta: SourceMeta) -> bytes:
        return self._get(meta.download_url, timeout=600).content

    def state_count(self, dataset_id: str, state: str) -> int:
        url = (f"{self.s.source_base}/datastore/query/{dataset_id}/0?count=true&limit=1&results=false"
               f"&conditions[0][property]=state&conditions[0][value]={state}")
        return int(self._get(url).json().get("count", 0))


class FileSource(Source):
    """Reads metadata and CSVs from a folder (tests and offline runs).
    Folder holds meta_<id>.json files and <id>.csv files."""

    def __init__(self, settings: Settings, folder: str | Path):
        super().__init__(settings)
        self.folder = Path(folder)

    def metadata_for(self, cfg) -> SourceMeta:
        return self.metadata(cfg.dataset_id)

    def metadata(self, dataset_id: str) -> SourceMeta:
        import json
        p = self.folder / f"meta_{dataset_id}.json"
        d = json.loads(p.read_text()) if p.exists() else {}
        dist = d.get("distribution") or [{}]
        return SourceMeta(dataset_id, d.get("title", dataset_id), d.get("modified"), d.get("released"),
                          (dist[0] or {}).get("downloadURL", f"file://{dataset_id}.csv"))

    def download(self, meta: SourceMeta) -> bytes:
        return (self.folder / f"{meta.dataset_id}.csv").read_bytes()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
