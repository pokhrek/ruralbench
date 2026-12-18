"""Supplemental CMS files that are too large, or too far from hospital data, for the regular load.

- Doctors and Clinicians: Facility Affiliation (27ea-46a8) and the National Downloadable File
  (mj5m-pzi6, about 900 MB). Both are streamed; only counts of clinicians by specialty for each
  hospital are kept. No clinician name or NPI is stored.
- Nursing homes: Provider Information (4pq5-n9py), the state's rows.
- Home health agencies (6jpm-sxkc), the state's rows.
Runs with the history mode (see run.py), so the daily refresh stays small."""
from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict

from rb.common.parse import parse_number

META = "{base}/metastore/schemas/dataset/items/{id}"
IDS = {"affiliation": "27ea-46a8", "clinicians": "mj5m-pzi6", "nursing_home": "4pq5-n9py", "home_health": "6jpm-sxkc"}


def _url(source, did):
    m = source._get(META.format(base=source.s.source_base, id=did)).json()
    return m["distribution"][0]["downloadURL"], m.get("modified")


def _stream(source, url):
    """Yields dict rows from a remote CSV without holding the file in memory."""
    with source.http.get(url, stream=True, timeout=1800) as r:
        r.raise_for_status()
        text = io.TextIOWrapper(io.BufferedReader(_Chunks(r.iter_content(1 << 20)), 1 << 20),
                                encoding="utf-8-sig", errors="replace", newline="")
        yield from csv.DictReader(text)


class _Chunks(io.RawIOBase):
    """File-like view of a stream of byte chunks."""
    def __init__(self, it):
        self.it, self.buf = it, b""

    def readable(self):
        return True

    def readinto(self, b):
        while not self.buf:
            try:
                self.buf = next(self.it)
            except StopIteration:
                return 0
        n = min(len(b), len(self.buf))
        b[:n], self.buf = self.buf[:n], self.buf[n:]
        return n


def _g(r, *names):
    for n in names:
        v = r.get(n)
        if v is not None and v.strip() != "":
            return v.strip()
    return None


def load_clinicians(store, source, hosp_ids, log):
    url, mod = _url(source, IDS["affiliation"])
    npi_hosp = defaultdict(set)
    for r in _stream(source, url):
        ccn = (_g(r, "Facility Affiliations Certification Number") or "").zfill(6)
        if ccn in hosp_ids and (_g(r, "facility_type") or "").lower().startswith("hospital"):
            npi_hosp[_g(r, "NPI")].add(ccn)
    log(f"clinicians: {len(npi_hosp)} clinicians affiliated with the state's hospitals")
    url2, mod2 = _url(source, IDS["clinicians"])
    spec = {}
    n = 0
    for r in _stream(source, url2):
        n += 1
        npi = _g(r, "NPI")
        if npi in npi_hosp and npi not in spec:
            spec[npi] = (_g(r, "pri_spec") or "Not listed").upper()
    log(f"clinicians: read {n:,} national rows, specialty found for {len(spec)}")
    counts = defaultdict(Counter)
    for npi, hs in npi_hosp.items():
        for h in hs:
            counts[h][spec.get(npi, "NOT LISTED")] += 1
    rows = [{"facility_id": h, "specialty": s, "clinicians": c} for h, cs in counts.items() for s, c in cs.items()]
    store.write("core.clinician_specialty", rows)
    return {"rows": len(rows), "modified": mod2}


def load_nursing_homes(store, source, state, log):
    url, mod = _url(source, IDS["nursing_home"])
    out = []
    for r in _stream(source, url):
        if _g(r, "State") != state:
            continue
        out.append({"ccn": _g(r, "CMS Certification Number (CCN)"), "name": _g(r, "Provider Name"),
                    "city": _g(r, "City/Town"), "county": _g(r, "County/Parish"), "zip": (_g(r, "ZIP Code") or "")[:5],
                    "beds": parse_number(_g(r, "Number of Certified Beds")), "ownership": _g(r, "Ownership Type"),
                    "overall": parse_number(_g(r, "Overall Rating")), "inspection": parse_number(_g(r, "Health Inspection Rating")),
                    "staffing": parse_number(_g(r, "Staffing Rating")), "quality": parse_number(_g(r, "QM Rating")),
                    "special_focus": _g(r, "Special Focus Status"), "abuse": _g(r, "Abuse Icon") == "Y",
                    "lat": parse_number(_g(r, "Latitude")), "lon": parse_number(_g(r, "Longitude"))})
    store.write("core.nursing_home", out)
    log(f"nursing homes: {len(out)}")
    return {"rows": len(out), "modified": mod}


def load_home_health(store, source, state, log):
    url, mod = _url(source, IDS["home_health"])
    out = []
    for r in _stream(source, url):
        if _g(r, "State") != state:
            continue
        out.append({"ccn": _g(r, "CMS Certification Number (CCN)"), "name": _g(r, "Provider Name"),
                    "city": _g(r, "City/Town"), "zip": (_g(r, "ZIP Code") or "")[:5], "ownership": _g(r, "Type of Ownership"),
                    "stars": parse_number(_g(r, "Quality of patient care star rating"))})
    store.write("core.home_health", out)
    log(f"home health agencies: {len(out)}")
    return {"rows": len(out), "modified": mod}


def load_supplemental(store, settings, source, log=print) -> dict:
    hosp_ids = {h["facility_id"] for h in store.read("core.hospital")}
    res = {}
    for name, fn in (("nursing_home", lambda: load_nursing_homes(store, source, settings.state, log)),
                     ("home_health", lambda: load_home_health(store, source, settings.state, log)),
                     ("clinicians", lambda: load_clinicians(store, source, hosp_ids, log))):
        try:
            res[name] = fn()
        except Exception as e:  # one supplemental file failing never blocks the others or the site
            log(f"{name}: skipped ({type(e).__name__}: {e})"[:300])
    return res
