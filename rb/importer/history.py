"""Quarterly history of hospital quality results from CMS's archived Provider Data Catalog snapshots.

CMS keeps every quarterly hospitals release for seven years as a ZIP of CSVs
(https://data.cms.gov/provider-data/archived-data/hospitals). For each snapshot not yet loaded this
reads the hospital-level files, keeps the state's rows, runs the same normalisers as the live load and
stores a compact table: release date, hospital, measure, value and collection period."""
from __future__ import annotations

import csv
import io
import re
import zipfile

from rb.common.config import load_dataset_config, load_measure_dim_seed
from rb.importer.normalize import normalize, read_csv_filtered

ARCHIVE_LIST = "{base}/archive/aggregate/theme/Hospitals/relative"
FIRST_YEAR = 2021  # about five years of quarterly releases


def _stem(name: str) -> str:
    """'xubh-q36u_2026-10-19_Hospital_General_Information.csv' and 'Hospital_General_Information.csv' -> same key."""
    n = name.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    n = re.sub(r"^[a-z0-9]{4}-[a-z0-9]{4}_\d{4}-\d{2}-\d{2}_", "", n)
    n = re.sub(r"FY_?\d{4}_?", "", n, flags=re.I)
    return re.sub(r"[^a-z]", "", n.lower())


ALIASES = [("rural emergency hospital", "reh"), ("hospital value-based purchasing", "hvbp"),
           ("hospital-acquired condition", "hac"), ("patient survey (hcahps)", "hcahps"),
           ("total performance score", "tps"), ("medicare spending per beneficiary", "medicare spending per patient")]


def _tokens(text: str) -> set[str]:
    t = text.lower()
    for a, b in ALIASES:
        t = t.replace(a, b)
    return {w for w in re.split(r"[^a-z0-9]+", t) if w and not w.isdigit() and w not in ("fy", "csv", "and", "the")}


def _name_score(title: str, filename: str) -> float:
    """How well a snapshot file name matches a dataset title (Jaccard overlap of words)."""
    a, b = _tokens(title), _tokens(_stem_raw(filename))
    return len(a & b) / len(a | b) if a | b else 0.0


def _stem_raw(name: str) -> str:
    n = name.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return re.sub(r"^[a-z0-9]{4}-[a-z0-9]{4}_\d{4}-\d{2}-\d{2}_", "", n)


def _value(kind, r):
    if kind == "hcahps":
        m = r["measure_id"]
        if m.endswith("STAR_RATING"):
            return r.get("star_rating"), r.get("star_rating_num")
        if m.endswith("LINEAR_SCORE"):
            return r.get("linear_mean"), r.get("linear_mean_num")
        return r.get("answer_percent"), r.get("answer_percent_num")
    return r.get("score_text"), r.get("score_num")


def snapshots(source) -> list[dict]:
    base = source.s.source_base
    data = source._get(ARCHIVE_LIST.format(base=base)).json()["data"]
    # full quarterly snapshots only; other entries hold just the datasets that changed in that update
    out = [d for d in data if d.get("type") == "theme" and "Snapshot" in (d.get("name") or "")
           and int(d["date"][:4]) >= FIRST_YEAR]
    return sorted(out, key=lambda d: d["date"])


def load_history(store, settings, source, log=print) -> int:
    state = settings.state
    cfgs = [c for c in load_dataset_config() if c.enabled and c.source == "pdc" and c.level == "hospital"]
    keep = {m for m, d in load_measure_dim_seed().items() if str(d.get("show_on_page")) in ("1", "True", "true")}
    keep |= {"STAR_OVERALL"}
    done = {r["release"] for r in store.read("ops.quality_snapshot")}
    hist = store.read("core.quality_history")
    snaps = snapshots(source)
    loaded = []
    root = source.s.source_base.split("/provider-data")[0]
    titles = {c.dataset_id: c.title for c in cfgs}
    want = {c.dataset_id: set(c.expected_columns) for c in cfgs if c.expected_columns}
    for snap in reversed(snaps):
        if snap["date"] in done:
            continue
        log(f"history {snap['date']}: downloading")
        data = source._get(root + snap["url"], timeout=600).content
        z = zipfile.ZipFile(io.BytesIO(data))
        names = [n for n in z.namelist() if n.lower().endswith(".csv") and "__MACOSX" not in n]
        # snapshot files carry no dataset id, so match each dataset to the file whose header fits it best
        best: dict[str, tuple[float, str]] = {}
        for n in names:
            with z.open(n) as f:
                head = f.readline().decode("utf-8-sig", "replace")
            cols = {c.strip().strip('"') for c in next(csv.reader([head]), [])}
            for did, exp in want.items():
                if len(exp & cols) / len(exp) < 0.8:
                    continue
                sc = _name_score(titles[did], n)
                if sc > 0.3 and sc > best.get(did, (0, ""))[0]:
                    best[did] = (sc, n)
        stems = {n: next(c for c in cfgs if c.dataset_id == did) for did, (_, n) in best.items()}
        rows = []
        for n in names:
            cfg = stems.get(n)
            if not cfg:
                continue
            try:
                _, _, srows = read_csv_filtered(z.read(n), cfg, state)
                tables = normalize(cfg, srows, state)
            except Exception as e:  # an old file with a different layout: skip it, keep the rest
                log(f"history {snap['date']} {n}: skipped ({type(e).__name__}: {e})"[:300])
                continue
            for r in tables.get("measure_result", []):
                if r["measure_id"] in keep:
                    t, v = _value("measure", r)
                    rows.append({"release": snap["date"], "facility_id": r["facility_id"], "measure_id": r["measure_id"],
                                 "value_text": t, "value_num": v, "period_start": r.get("start_date"), "period_end": r.get("end_date")})
            for r in tables.get("hcahps_result", []):
                if r["measure_id"] in keep:
                    t, v = _value("hcahps", r)
                    rows.append({"release": snap["date"], "facility_id": r["facility_id"], "measure_id": r["measure_id"],
                                 "value_text": t, "value_num": v, "period_start": r.get("start_date"), "period_end": r.get("end_date")})
            for r in tables.get("hospital", []):
                rows.append({"release": snap["date"], "facility_id": r["facility_id"], "measure_id": "STAR_OVERALL",
                             "value_text": r.get("overall_rating"), "value_num": r.get("overall_rating_num"),
                             "period_start": None, "period_end": None})
        # one row per release, hospital and measure
        uniq = {(r["release"], r["facility_id"], r["measure_id"]): r for r in rows}
        hist = [r for r in hist if r["release"] != snap["date"]] + list(uniq.values())
        done.add(snap["date"])
        loaded.append({"release": snap["date"], "rows": len(uniq), "url": snap["url"]})
        log(f"history {snap['date']}: {len(uniq)} rows")
    if loaded:
        store.write("core.quality_history", hist)
        store.write("ops.quality_snapshot", store.read("ops.quality_snapshot") + loaded)
    return len(loaded)
