"""Turn one CMS CSV into rows for the core tables.

Values are stored exactly as published (text), with a parsed number beside them.
Every normaliser returns {core_table: [rows]} plus the key columns for each table."""
from __future__ import annotations

import csv
import io
from typing import Iterable

from rb.common.config import DatasetConfig
from rb.common.parse import parse_date, parse_number, slugify

# CMS spells the same measure differently in different files.
MEASURE_ALIASES = {"MSPB_1": "MSPB-1"}

KEYS = {
    "hospital": ("facility_id",),
    "measure_result": ("facility_id", "source_dataset", "measure_id"),
    "hcahps_result": ("facility_id", "measure_id"),
    "benchmark": ("geo_level", "source_dataset", "measure_id"),
    "measure_dates": ("measure_id",),
    "footnote": ("footnote_code",),
}


def mid(v: str) -> str:
    v = (v or "").strip()
    return MEASURE_ALIASES.get(v, v)


def read_csv(data: bytes | str) -> tuple[list[str], list[dict]]:
    text = data.decode("utf-8-sig") if isinstance(data, bytes) else data.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def read_csv_filtered(data: bytes, cfg: DatasetConfig, state: str) -> tuple[list[str], int, list[dict]]:
    """Streams the file and keeps only the state's rows, so a 500,000-row national
    file never sits in memory as dictionaries. Returns (header, rows_in_file, state_rows)."""
    text = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig", newline="")
    reader = csv.DictReader(text)
    total = 0
    keep = []
    st = state.upper()
    for r in reader:
        total += 1
        if not cfg.state_filter or (r.get("State") or "").strip().upper() == st:
            keep.append(r)
    return list(reader.fieldnames or []), total, keep


def check_schema(cfg: DatasetConfig, header: list[str]) -> tuple[list[str], list[str]]:
    """Returns (missing, added) against expected columns."""
    exp = set(cfg.expected_columns)
    have = set(header)
    return sorted(exp - have), sorted(have - exp)


def _g(r: dict, *names: str) -> str | None:
    for n in names:
        if n in r and r[n] is not None:
            return r[n].strip()
    return None


def _hospital(cfg, rows):
    out = []
    for r in rows:
        name = _g(r, "Facility Name") or ""
        city = _g(r, "City/Town") or ""
        htype = _g(r, "Hospital Type") or ""
        rating = _g(r, "Hospital overall rating")
        fid = _g(r, "Facility ID")
        out.append({
            "facility_id": fid,
            "name": name,
            "address": _g(r, "Address"),
            "city": city,
            "state": _g(r, "State"),
            "zip": _g(r, "ZIP Code"),
            "county": _g(r, "County/Parish"),
            "phone": _g(r, "Telephone Number"),
            "hospital_type": htype,
            "ownership": _g(r, "Hospital Ownership"),
            "emergency_services": _g(r, "Emergency Services"),
            "birthing_friendly": _g(r, "Meets criteria for birthing friendly designation"),
            "overall_rating": rating,
            "overall_rating_num": parse_number(rating),
            "overall_rating_footnote": _g(r, "Hospital overall rating footnote"),
            "critical_access": htype == "Critical Access Hospitals",
            "rural_emergency": htype == "Rural Emergency Hospital",
            "mort_better": parse_number(_g(r, "Count of MORT Measures Better")),
            "mort_no_different": parse_number(_g(r, "Count of MORT Measures No Different")),
            "mort_worse": parse_number(_g(r, "Count of MORT Measures Worse")),
            "safety_better": parse_number(_g(r, "Count of Safety Measures Better")),
            "safety_no_different": parse_number(_g(r, "Count of Safety Measures No Different")),
            "safety_worse": parse_number(_g(r, "Count of Safety Measures Worse")),
            "readm_better": parse_number(_g(r, "Count of READM Measures Better")),
            "readm_no_different": parse_number(_g(r, "Count of READM Measures No Different")),
            "readm_worse": parse_number(_g(r, "Count of READM Measures Worse")),
            "slug": slugify(f"{name} {city}"),
            "source_dataset": cfg.dataset_id,
        })
    return {"hospital": out}


def _measure_hospital(cfg, rows):
    out = []
    for r in rows:
        score = _g(r, "Score")
        out.append({
            "facility_id": _g(r, "Facility ID"),
            "source_dataset": cfg.dataset_id,
            "subject": cfg.subject,
            "measure_id": mid(_g(r, "Measure ID")),
            "measure_name": _g(r, "Measure Name"),
            "condition": _g(r, "Condition"),
            "compared_to_national": _g(r, "Compared to National"),
            "score_text": score,
            "score_num": parse_number(score),
            "denominator": _g(r, "Denominator"),
            "sample": _g(r, "Sample"),
            "lower_estimate": parse_number(_g(r, "Lower Estimate")),
            "higher_estimate": parse_number(_g(r, "Higher Estimate")),
            "number_of_patients": _g(r, "Number of Patients"),
            "number_of_patients_returned": _g(r, "Number of Patients Returned"),
            "footnote": _g(r, "Footnote"),
            "start_date": parse_date(_g(r, "Start Date")),
            "end_date": parse_date(_g(r, "End Date")),
        })
    return {"measure_result": out}


def _hcahps_hospital(cfg, rows):
    out = []
    for r in rows:
        star = _g(r, "Patient Survey Star Rating")
        pct = _g(r, "HCAHPS Answer Percent")
        lin = _g(r, "HCAHPS Linear Mean Value")
        out.append({
            "facility_id": _g(r, "Facility ID"),
            "measure_id": mid(_g(r, "HCAHPS Measure ID")),
            "question": _g(r, "HCAHPS Question"),
            "answer_description": _g(r, "HCAHPS Answer Description"),
            "star_rating": star,
            "star_rating_num": parse_number(star),
            "star_rating_footnote": _g(r, "Patient Survey Star Rating Footnote"),
            "answer_percent": pct,
            "answer_percent_num": parse_number(pct),
            "answer_percent_footnote": _g(r, "HCAHPS Answer Percent Footnote"),
            "linear_mean": lin,
            "linear_mean_num": parse_number(lin),
            "completed_surveys": _g(r, "Number of Completed Surveys"),
            "completed_surveys_footnote": _g(r, "Number of Completed Surveys Footnote"),
            "response_rate": _g(r, "Survey Response Rate Percent"),
            "response_rate_footnote": _g(r, "Survey Response Rate Percent Footnote"),
            "start_date": parse_date(_g(r, "Start Date")),
            "end_date": parse_date(_g(r, "End Date")),
        })
    return {"hcahps_result": out}


def _geo(cfg, r, state):
    return state if cfg.level == "state" else "NATION"


def _benchmark(cfg, rows, state):
    out = []
    for r in rows:
        score = _g(r, "Score", "National Rate")
        if score is None:
            score = _g(r, "National Median")
        out.append({
            "geo_level": _geo(cfg, r, state),
            "source_dataset": cfg.dataset_id,
            "subject": cfg.subject,
            "measure_id": mid(_g(r, "Measure ID")),
            "measure_name": _g(r, "Measure Name"),
            "score_text": score,
            "score_num": parse_number(score),
            "national_median": _g(r, "National Median"),
            "hospitals_worse": _g(r, "Number of Hospitals Worse"),
            "hospitals_same": _g(r, "Number of Hospitals Same"),
            "hospitals_better": _g(r, "Number of Hospitals Better"),
            "hospitals_too_few": _g(r, "Number of Hospitals Too Few"),
            "footnote": _g(r, "Footnote", "Footnote - Score"),
            "start_date": parse_date(_g(r, "Start Date")),
            "end_date": parse_date(_g(r, "End Date")),
        })
    return {"benchmark": out}


def _hcahps_benchmark(cfg, rows, state):
    out = []
    for r in rows:
        pct = _g(r, "HCAHPS Answer Percent")
        out.append({
            "geo_level": _geo(cfg, r, state),
            "source_dataset": cfg.dataset_id,
            "subject": cfg.subject,
            "measure_id": mid(_g(r, "HCAHPS Measure ID")),
            "measure_name": _g(r, "HCAHPS Answer Description") or _g(r, "HCAHPS Question"),
            "score_text": pct,
            "score_num": parse_number(pct),
            "national_median": None,
            "hospitals_worse": None, "hospitals_same": None, "hospitals_better": None,
            "hospitals_too_few": None,
            "footnote": _g(r, "Footnote"),
            "start_date": parse_date(_g(r, "Start Date")),
            "end_date": parse_date(_g(r, "End Date")),
        })
    return {"benchmark": out}


def _measure_dates(cfg, rows):
    return {"measure_dates": [{
        "measure_id": mid(_g(r, "Measure ID")),
        "measure_name": _g(r, "Measure Name"),
        "start_quarter": _g(r, "Measure Start Quarter"),
        "start_date": parse_date(_g(r, "Start Date")),
        "end_quarter": _g(r, "Measure End Quarter"),
        "end_date": parse_date(_g(r, "End Date")),
    } for r in rows]}


def _footnote(cfg, rows):
    return {"footnote": [{"footnote_code": _g(r, "Footnote"), "footnote_text": _g(r, "Footnote Text")}
                         for r in rows]}


def filter_state(cfg: DatasetConfig, rows: Iterable[dict], state: str) -> list[dict]:
    if not cfg.state_filter:
        return list(rows)
    return [r for r in rows if (r.get("State") or "").strip().upper() == state.upper()]


def normalize(cfg: DatasetConfig, rows: list[dict], state: str) -> dict[str, list[dict]]:
    k = cfg.kind
    if k == "hospital_info":
        return _hospital(cfg, rows)
    if k == "measure_hospital":
        return _measure_hospital(cfg, rows)
    if k == "hcahps_hospital":
        return _hcahps_hospital(cfg, rows)
    if k == "benchmark":
        return _benchmark(cfg, rows, state)
    if k == "hcahps_benchmark":
        return _hcahps_benchmark(cfg, rows, state)
    if k == "measure_dates":
        return _measure_dates(cfg, rows)
    if k == "footnote":
        return _footnote(cfg, rows)
    raise ValueError(f"No normaliser for kind {k!r} ({cfg.dataset_id})")
