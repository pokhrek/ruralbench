"""Reporting tables (rb_mart). Built from the core tables after every load.

Calculations the site adds (documented on /methodology/):
- Texas value: CMS's published Texas figure when there is one; otherwise the median of
  Texas hospitals' published values, labelled "Texas hospital median".
- Texas rank and percentile: only among hospitals with a published numeric value, and only
  for measures with a clear direction. Suppressed values are never ranked."""
from __future__ import annotations

import statistics
from collections import Counter, defaultdict

from rb.common.config import Settings, load_measure_dim_seed
from rb.common.parse import footnote_codes, slugify
from rb.common.store import Store, now_utc

HEADLINE = {
    "patient_star": "H_STAR_RATING",
    "recommend_pct": "H_RECMND_DY",
    "readmission_rate": "Hybrid_HWR",
    "death_rate": "Hybrid_HWM",
    "mspb_ratio": "MSPB-1",
}
DOMAINS = [
    ("experience", "Patient experience"),
    ("readmissions", "Readmissions and unplanned visits"),
    ("deaths", "Deaths and complications"),
    ("infections", "Infections"),
    ("timely", "Timely and effective care"),
    ("spending", "Medicare spending per beneficiary"),
    ("maternal", "Maternal health"),
    ("imaging", "Outpatient imaging"),
    ("rural", "Rural emergency hospital measures"),
    ("programs", "Medicare payment programs"),
]
SUBJECT_TO_DOMAIN = {d: d for d in ("experience", "readmissions", "deaths", "infections", "timely", "spending",
                                     "maternal", "imaging", "rural", "programs")}


def _hcahps_value(r: dict) -> tuple[str | None, float | None, str | None]:
    m = r["measure_id"]
    if m.endswith("STAR_RATING"):
        return r.get("star_rating"), r.get("star_rating_num"), r.get("star_rating_footnote")
    if m.endswith("LINEAR_SCORE"):
        return r.get("linear_mean"), r.get("linear_mean_num"), r.get("answer_percent_footnote")
    return r.get("answer_percent"), r.get("answer_percent_num"), r.get("answer_percent_footnote")


def _period(start, end):
    return {"period_start": start, "period_end": end}


def build_measure_dim(store: Store, results: list[dict]) -> tuple[list[dict], list[dict]]:
    seed = load_measure_dim_seed()
    seen: dict[str, dict] = {}
    for r in results:
        seen.setdefault(r["measure_id"], r)
    dim, review = [], []
    for m, r in seen.items():
        s = seed.get(m)
        if s:
            dim.append({
                "measure_id": m, "official_name": r.get("measure_name") or "", "plain_name": s["plain_name"],
                "domain": s["domain"], "unit": s["unit"],
                "higher_is_better": None if s["higher_is_better"] == "" else s["higher_is_better"] == "1",
                "display_order": int(s["display_order"]), "show_on_page": s["show_on_page"] == "1",
                "headline": s["headline"] == "1", "seeded": True})
        else:
            d = {"measure_id": m, "official_name": r.get("measure_name") or m, "plain_name": r.get("measure_name") or m,
                 "domain": r.get("domain") or "other", "unit": "", "higher_is_better": None,
                 "display_order": 9999, "show_on_page": False, "headline": False, "seeded": False}
            dim.append(d)
            review.append(d)
    store.write("core.measure_dim", dim)
    return dim, review


FIN_METRICS = [  # (column, label, unit) shown with Texas and peer-group medians
    ("operating_margin", "Operating margin", "percent"),
    ("total_margin", "Total margin", "percent"),
    ("uncompensated_care_pct", "Uncompensated care as a share of costs", "percent"),
    ("current_ratio", "Current ratio (current assets / current liabilities)", "ratio"),
    ("occupancy_pct", "Bed occupancy", "percent"),
    ("medicare_day_share", "Share of inpatient days paid by Medicare", "percent"),
    ("medicaid_day_share", "Share of inpatient days paid by Medicaid", "percent"),
    ("cost_to_charge_ratio", "Cost-to-charge ratio", "ratio"),
]


def bed_band(beds):
    if beds is None:
        return "Unknown"
    if beds <= 25:
        return "1 to 25 beds"
    if beds < 100:
        return "26 to 99 beds"
    if beds < 300:
        return "100 to 299 beds"
    return "300 or more beds"


def _div(a, b, scale=1.0, nd=1):
    if a is None or b is None or b == 0:
        return None
    return round(a / b * scale, nd)


def _median(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def build_finance(fin_rows: list[dict], hosp_ids: set) -> tuple[list[dict], dict]:
    out = []
    for f in fin_rows:
        if f["facility_id"] not in hosp_ids:
            continue
        npr = f.get("net_patient_revenue")
        npr = npr if npr and npr > 0 else None
        opex = f.get("operating_expense")
        daily = (opex - (f.get("depreciation") or 0)) / 365 if opex and opex > 0 else None
        r = dict(f)
        r.update(
            operating_margin=_div(f.get("net_income_patients"), npr, 100),
            total_margin=_div(f.get("net_income"), (npr + (f.get("other_income") or 0)) if npr else None, 100),
            uncompensated_care_pct=_div(f.get("uncompensated_care_cost"), f.get("total_costs"), 100),
            days_cash_on_hand=_div(f.get("cash"), daily, 1, 0),
            current_ratio=_div(f.get("current_assets"), f.get("current_liabilities"), 1, 2),
            occupancy_pct=_div(f.get("total_days"), f.get("bed_days_available"), 100),
            medicare_day_share=_div(f.get("medicare_days"), f.get("total_days"), 100),
            medicaid_day_share=_div(f.get("medicaid_days"), f.get("total_days"), 100),
            bed_band=bed_band(f.get("beds")),
        )
        # clamp values that only arise from incomplete reports
        for k in ("operating_margin", "total_margin"):
            if r[k] is not None and abs(r[k]) > 200:
                r[k] = None
        out.append(r)
    bands = defaultdict(list)
    for r in out:
        bands[r["bed_band"]].append(r)
    medians = {"Texas": {m: _median(r[m] for r in out) for m, _, _ in FIN_METRICS}}
    for b, rs in bands.items():
        medians[b] = {m: _median(r[m] for r in rs) for m, _, _ in FIN_METRICS}
        medians[b]["_count"] = len(rs)
    medians["Texas"]["_count"] = len(out)
    return out, medians


def build_drg(drg_rows: list[dict], hosp_ids: set) -> tuple[list[dict], list[dict]]:
    rows = [r for r in drg_rows if r["facility_id"] in hosp_ids]
    by = defaultdict(list)
    for r in rows:
        by[r["drg_code"]].append(r)
    summary = []
    med = {}
    for code, rs in by.items():
        dis = sum(r["discharges"] or 0 for r in rs)
        pay = [r["avg_medicare_payment"] for r in rs if r["avg_medicare_payment"] is not None]
        med[code] = _median(pay)
        wavg = (sum((r["avg_medicare_payment"] or 0) * (r["discharges"] or 0) for r in rs) / dis) if dis else None
        summary.append({"drg_code": code, "drg_desc": rs[0]["drg_desc"], "hospitals": len(rs), "discharges": dis,
                        "median_medicare_payment": med[code],
                        "avg_medicare_payment": round(wavg, 2) if wavg else None,
                        "slug": slugify(f"{code} {rs[0]['drg_desc']}")})
    summary.sort(key=lambda r: -r["discharges"])
    hosp = [{**r, "tx_median_medicare_payment": med.get(r["drg_code"])} for r in rows]
    return summary, hosp


def _haversine_mi(a, b):
    import math
    (la1, lo1), (la2, lo2) = a, b
    p1, p2 = math.radians(la1), math.radians(la2)
    dp, dl = p2 - p1, math.radians(lo2 - lo1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def load_geo():
    """County outlines (SVG) and ZIP centroids shipped in seeds/ (see seeds/NOTICE.md)."""
    import csv
    import json
    from rb.common.config import SEEDS
    counties = json.loads((SEEDS / "tx_counties.json").read_text())
    zips = {r["zip"]: (float(r["lat"]), float(r["lon"])) for r in csv.DictReader(open(SEEDS / "tx_zip_centroids.csv"))}
    # county centroid = centre of the projected path's bounding box, converted back to lat/lon
    k, minx, maxy, sc = counties["k"], counties["minx"], counties["maxy"], counties["scale"]
    import re as _re
    cent = {}
    for fips, c in counties["counties"].items():
        nums = [float(v) for v in _re.findall(r"-?\d+(?:\.\d+)?", c["d"])]
        xs, ys = nums[0::2], nums[1::2]
        x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        cent[c["name"].upper()] = {"fips": fips, "lat": maxy - y / sc, "lon": (x / sc + minx) / k, "x": x, "y": y}
    return counties, zips, cent


def project(counties, lat, lon):
    return (round((lon * counties["k"] - counties["minx"]) * counties["scale"], 1),
            round((counties["maxy"] - lat) * counties["scale"], 1))


def build_marts(store: Store, settings: Settings, run: dict | None = None) -> dict:
    hospitals = store.read("core.hospital")
    measures = store.read("core.measure_result")
    hcahps = store.read("core.hcahps_result")
    bench = store.read("core.benchmark")
    footnotes = {f["footnote_code"]: f["footnote_text"] for f in store.read("core.footnote")}
    mdates = {d["measure_id"]: d for d in store.read("core.measure_dates")}
    state = settings.state

    # unify hospital-level results
    results: list[dict] = []
    for r in measures:
        results.append({
            "facility_id": r["facility_id"], "measure_id": r["measure_id"], "measure_name": r.get("measure_name"),
            "domain": SUBJECT_TO_DOMAIN.get(r.get("subject"), "other"), "source_dataset": r["source_dataset"],
            "value_text": r.get("score_text"), "value_num": r.get("score_num"),
            "compared_to_national": r.get("compared_to_national"),
            "lower_estimate": r.get("lower_estimate"), "higher_estimate": r.get("higher_estimate"),
            "denominator": r.get("denominator"), "footnote": r.get("footnote"),
            **_period(r.get("start_date"), r.get("end_date"))})
    for r in hcahps:
        text, num, fn = _hcahps_value(r)
        results.append({
            "facility_id": r["facility_id"], "measure_id": r["measure_id"],
            "measure_name": r.get("answer_description") or r.get("question"), "domain": "experience",
            "source_dataset": "dgck-syfz", "value_text": text, "value_num": num,
            "compared_to_national": None, "lower_estimate": None, "higher_estimate": None,
            "denominator": r.get("completed_surveys"), "footnote": fn,
            **_period(r.get("start_date"), r.get("end_date"))})

    dim_rows, review = build_measure_dim(store, results)
    dim = {d["measure_id"]: d for d in dim_rows}

    bench_by = defaultdict(dict)  # measure_id -> geo -> row
    for b in bench:
        bench_by[b["measure_id"]].setdefault(b["geo_level"], b)

    by_measure = defaultdict(list)
    for r in results:
        by_measure[r["measure_id"]].append(r)

    hosp_ids = {h["facility_id"] for h in hospitals}
    hm_rows: list[dict] = []
    for m, rows in by_measure.items():
        d = dim[m]
        hib = d["higher_is_better"]
        nums = [r["value_num"] for r in rows if r["value_num"] is not None and r["facility_id"] in hosp_ids]
        tx_b = bench_by[m].get(state)
        nat_b = bench_by[m].get("NATION")
        tx_val, tx_basis = (tx_b["score_num"], "CMS state figure") if tx_b and tx_b.get("score_num") is not None \
            else ((statistics.median(nums), "Texas hospital median") if nums else (None, None))
        nat_val = nat_b.get("score_num") if nat_b else None
        if m == "MSPB-1" and nat_val is None:
            nat_val = 1.0
        ranked = []
        if hib is not None:
            ranked = sorted({v for v in nums}, reverse=hib)
        md = mdates.get(m, {})
        for r in rows:
            v = r["value_num"]
            rank = pct = None
            if hib is not None and v is not None and r["facility_id"] in hosp_ids:
                better = sum(1 for x in nums if (x > v if hib else x < v))
                rank = better + 1
                worse_or_equal = sum(1 for x in nums if (x <= v if hib else x >= v))
                pct = round(100 * worse_or_equal / len(nums))
            codes = footnote_codes(r["footnote"])
            hm_rows.append({
                **r,
                "plain_name": d["plain_name"], "official_name": d["official_name"] or r.get("measure_name"),
                "domain": d["domain"] if d["seeded"] else r["domain"], "unit": d["unit"],
                "higher_is_better": hib, "display_order": d["display_order"], "show_on_page": d["show_on_page"],
                "headline": d["headline"],
                "footnote_text": " ".join(f"({c}) {footnotes.get(c, '')}".strip() for c in codes) or None,
                "tx_value": tx_val, "tx_value_basis": tx_basis, "national_value": nat_val,
                "tx_rank": rank, "tx_ranked_count": len(nums) if rank else None, "tx_percentile": pct,
                "period_start": r.get("period_start") or md.get("start_date"),
                "period_end": r.get("period_end") or md.get("end_date"),
            })

    # hospital_summary
    by_fac = defaultdict(dict)
    for r in hm_rows:
        by_fac[r["facility_id"]][r["measure_id"]] = r
    summary = []
    for h in hospitals:
        ms = by_fac.get(h["facility_id"], {})
        row = {k: h.get(k) for k in ("facility_id", "name", "address", "city", "county", "zip", "phone",
                                     "hospital_type", "ownership", "emergency_services", "overall_rating",
                                     "overall_rating_num", "overall_rating_footnote", "critical_access",
                                     "rural_emergency", "slug", "birthing_friendly")}
        row["county_slug"] = slugify(h.get("county") or "unknown")
        row["city_slug"] = slugify(h.get("city") or "unknown")
        row["url_path"] = f"/hospital/{h['facility_id']}-{h['slug']}/"
        for col, m in HEADLINE.items():
            r = ms.get(m)
            row[col] = r["value_num"] if r else None
            row[col + "_text"] = r["value_text"] if r else None
        row["measures_published"] = sum(1 for r in ms.values() if r["value_num"] is not None and r["show_on_page"])
        summary.append(row)
    summary.sort(key=lambda r: r["name"])

    # ---- cost reports, inpatient volumes and DRGs
    hosp_set = {h["facility_id"] for h in hospitals}
    finance, fin_medians = build_finance(store.read("core.hospital_finance"), hosp_set)
    fin_by = {f["facility_id"]: f for f in finance}
    inpatient = [r for r in store.read("core.inpatient_summary") if r["facility_id"] in hosp_set]
    inp_by = {r["facility_id"]: r for r in inpatient}
    inp_median = _median(r["medicare_payment_per_discharge"] for r in inpatient)
    drg_summary, hosp_drg = build_drg(store.read("core.drg_result"), hosp_set)
    for row in summary:
        f = fin_by.get(row["facility_id"], {})
        i = inp_by.get(row["facility_id"], {})
        row.update(beds=f.get("beds"), bed_band=f.get("bed_band") or bed_band(None),
                   rural_urban=f.get("rural_urban"), operating_margin=f.get("operating_margin"),
                   uncompensated_care_pct=f.get("uncompensated_care_pct"), net_patient_revenue=f.get("net_patient_revenue"),
                   medicare_discharges=i.get("discharges"),
                   medicare_payment_per_discharge=i.get("medicare_payment_per_discharge"))
    # ---- peer groups: bed size x rural/urban (cost report; critical access counts as rural)
    for row in summary:
        rural = row.get("rural_urban") or ("Rural" if row["critical_access"] or row["rural_emergency"] else None)
        row["rural_urban"] = rural
        row["peer_group"] = f"{row['bed_band']}, {rural.lower()}" if rural and row["bed_band"] != "Unknown" else row["bed_band"]
    peer_of = {r["facility_id"]: r["peer_group"] for r in summary}
    pg = defaultdict(list)
    for f in finance:
        f["peer_group"] = peer_of.get(f["facility_id"], f["bed_band"])
        pg[f["peer_group"]].append(f)
    for g, rs in pg.items():
        fin_medians[g] = {m: _median(r[m] for r in rs) for m, _, _ in FIN_METRICS}
        fin_medians[g]["_count"] = len(rs)

    # ---- financial health flags (neutral, factual; documented on /methodology/#flags)
    for f in finance:
        flags = []
        if f["operating_margin"] is not None and f["operating_margin"] < 0:
            flags.append("Negative operating margin")
        if f["total_margin"] is not None and f["total_margin"] < 0:
            flags.append("Negative total margin")
        if f["current_ratio"] is not None and f["current_ratio"] < 1:
            flags.append("Current liabilities exceed current assets")
        if f["occupancy_pct"] is not None and f["occupancy_pct"] < 20:
            flags.append("Bed occupancy under 20%")
        f["flags"] = "; ".join(flags)
        f["flag_count"] = len(flags)

    # ---- finance trends (latest report plus earlier years)
    hist = defaultdict(list)
    for r in store.read("core.finance_history") + [dict(f, source_dataset="hcris") for f in finance]:
        if r["facility_id"] not in hosp_set or not r.get("fiscal_year_end"):
            continue
        npr = r.get("net_patient_revenue")
        npr = npr if npr and npr > 0 else None
        om = _div(r.get("net_income_patients"), npr, 100)
        hist[r["facility_id"]].append({"fy_end": r["fiscal_year_end"], "net_patient_revenue": r.get("net_patient_revenue"),
                                       "operating_margin": om if om is None or abs(om) <= 200 else None,
                                       "beds": r.get("beds"), "uncompensated_care_cost": r.get("uncompensated_care_cost")})
    finance_trend = []
    for fid, rs in hist.items():
        seen = {}
        for r in sorted(rs, key=lambda r: r["fy_end"]):
            seen[r["fy_end"][:7]] = r
        for r in seen.values():
            finance_trend.append({"facility_id": fid, **r})
    trend_by = defaultdict(list)
    for r in finance_trend:
        trend_by[r["facility_id"]].append(r)

    # ---- locations, distance to nearest emergency department
    counties_geo, zips, cent = load_geo()
    er = []
    for row in summary:
        c = cent.get((row.get("county") or "").upper())
        ll = zips.get((row.get("zip") or "")[:5]) or ((c["lat"], c["lon"]) if c else None)
        row["lat"], row["lon"] = (round(ll[0], 4), round(ll[1], 4)) if ll else (None, None)
        row["county_fips"] = c["fips"] if c else None
        if ll and row.get("emergency_services") == "Yes":
            er.append((row["facility_id"], ll))
    for row in summary:
        if row["lat"] is None:
            row["nearest_er_miles"] = None
            continue
        ds = [(_haversine_mi((row["lat"], row["lon"]), ll), fid) for fid, ll in er if fid != row["facility_id"]]
        d, fid = min(ds) if ds else (None, None)
        row["nearest_er_miles"] = round(d, 1) if d is not None else None
        row["nearest_er_id"] = fid
    county_er = {}
    for name, c in cent.items():
        ds = [_haversine_mi((c["lat"], c["lon"]), ll) for _, ll in er]
        county_er[name] = round(min(ds), 1) if ds else None

    store.write("mart.hospital_finance", finance)
    store.write("mart.finance_trend", finance_trend)
    store.write("mart.finance_benchmark", [{"group": g, **{k: v for k, v in m.items()}} for g, m in fin_medians.items()])
    store.write("mart.inpatient", inpatient)
    store.write("mart.drg_summary", drg_summary)
    store.write("mart.hospital_drg", hosp_drg)

    # measure_ranking (shown measures with numeric values, ordered)
    ranking = sorted(
        [{k: r[k] for k in ("measure_id", "plain_name", "domain", "facility_id", "value_num", "value_text",
                            "tx_rank", "tx_ranked_count", "tx_percentile", "compared_to_national")}
         for r in hm_rows if r["show_on_page"] and r["facility_id"] in hosp_ids],
        key=lambda r: (r["measure_id"], r["tx_rank"] if r["tx_rank"] is not None else 10**9))

    # county context (Medicare population, latest year) and county map data
    ctx = store.read("core.county_context")
    latest_year = max((r["year"] for r in ctx), default=None)
    ctx_latest = {(r["geo_level"], r["name"].upper()): r for r in ctx if r["year"] == latest_year}
    ctx_trend = defaultdict(list)
    for r in ctx:
        ctx_trend[(r["geo_level"], r["name"].upper())].append({"year": r["year"], "pymt": r["pymt_per_capita_std"],
                                                              "benes": r["benes_total"]})

    # geo_summary
    geo = []
    for level, key in (("county", "county"), ("city", "city")):
        groups = defaultdict(list)
        for s in summary:
            groups[s[key] or "Unknown"].append(s)
        for name, hs in sorted(groups.items()):
            rated = [h["overall_rating_num"] for h in hs if h["overall_rating_num"] is not None]
            cx = ctx_latest.get(("county", name.upper()), {}) if level == "county" else {}
            geo.append({**{f"ctx_{k}": v for k, v in cx.items() if k not in ("geo_level", "geo_code", "name")},
                        "nearest_er_miles": county_er.get(name.upper()) if level == "county" else None,
                        "geo_level": level, "name": name, "slug": slugify(name), "hospitals": len(hs),
                        "rated_hospitals": len(rated),
                        "avg_overall_rating": round(sum(rated) / len(rated), 2) if rated else None,
                        "critical_access": sum(1 for h in hs if h["critical_access"]),
                        "facility_ids": ",".join(h["facility_id"] for h in hs)})

    # state_summary
    rating_dist = Counter(s["overall_rating"] or "Not Available" for s in summary)
    headline_cmp = []
    for col, m in HEADLINE.items():
        rows = by_measure.get(m) or []
        if not rows:
            continue
        sample = next((r for r in hm_rows if r["measure_id"] == m), None)
        if sample:
            headline_cmp.append({"measure_id": m, "plain_name": sample["plain_name"], "unit": sample["unit"],
                                 "tx_value": sample["tx_value"], "tx_value_basis": sample["tx_value_basis"],
                                 "national_value": sample["national_value"]})
    rated = [s["overall_rating_num"] for s in summary if s["overall_rating_num"] is not None]
    state_summary = {
        "state": state, "hospitals": len(summary),
        "critical_access": sum(1 for s in summary if s["critical_access"]),
        "rural_emergency": sum(1 for s in summary if s["rural_emergency"]),
        "rated_hospitals": len(rated),
        "avg_overall_rating": round(sum(rated) / len(rated), 2) if rated else None,
        "by_type": dict(Counter(s["hospital_type"] for s in summary).most_common()),
        "by_ownership": dict(Counter(s["ownership"] for s in summary).most_common()),
        "rating_distribution": {k: rating_dist.get(k, 0) for k in ("5", "4", "3", "2", "1", "Not Available")},
        "headline": headline_cmp,
        "counties": len({s["county"] for s in summary}),
        "finance_hospitals": len(finance),
        "median_operating_margin": fin_medians["Texas"].get("operating_margin"),
        "negative_operating_margin": sum(1 for f in finance if (f["operating_margin"] or 0) < 0 and f["operating_margin"] is not None),
        "uncompensated_care_total": round(sum(f.get("uncompensated_care_cost") or 0 for f in finance)),
        "medicare_discharges_total": round(sum(r.get("discharges") or 0 for r in inpatient)),
        "drgs": len(drg_summary),
        "by_bed_band": dict(Counter(s.get("bed_band") for s in summary).most_common()),
    }

    runs = store.read("ops.load_run")
    ok = [r for r in runs if r.get("status") in ("success", "partial")]
    loaded_at = (run or {}).get("started_at") if run and run.get("mode") != "publish" else None
    if not loaded_at and ok:
        loaded_at = max(r["started_at"] for r in ok)
    release = (run or {}).get("source_release_date") or (max(
        (r["source_release_date"] for r in ok if r.get("source_release_date")), default=None))
    last_load = {"data_loaded_at": loaded_at or now_utc(), "source_release_date": release,
                 "run_id": (run or {}).get("run_id"), "hospitals": len(summary),
                 "total_rows": len(measures) + len(hcahps) + len(bench) + len(hospitals),
                 "built_at": now_utc()}

    prev = {r["facility_id"]: r for r in store.read("mart.hospital_summary")}
    changes = []
    stamp = now_utc()
    if prev:
        for r in summary:
            o = prev.get(r["facility_id"])
            if not o:
                changes.append({"at": stamp, "facility_id": r["facility_id"], "name": r["name"], "url_path": r["url_path"],
                                "what": "Newly listed hospital", "old": None, "new": None})
                continue
            for col, label in (("overall_rating", "Overall star rating"), ("patient_star", "Patient survey star rating"),
                               ("readmission_rate", "Hospital-wide readmission rate"), ("death_rate", "Hospital-wide death rate"),
                               ("emergency_services", "Emergency services")):
                a, b = o.get(col), r.get(col)
                if str(a) != str(b) and not (a is None and b is None):
                    changes.append({"at": stamp, "facility_id": r["facility_id"], "name": r["name"],
                                    "url_path": r["url_path"], "what": label, "old": None if a is None else str(a),
                                    "new": None if b is None else str(b)})
        ids = {r["facility_id"] for r in summary}
        for fid, o in prev.items():
            if fid not in ids:
                changes.append({"at": stamp, "facility_id": fid, "name": o["name"], "url_path": o["url_path"],
                                "what": "No longer listed", "old": None, "new": None})
    change_log = (store.read("ops.change_log") + changes)[-2000:]
    if changes:
        store.write("ops.change_log", change_log)
    store.write("mart.hospital_summary", summary)
    store.write("mart.hospital_measure", hm_rows)
    store.write("mart.measure_ranking", ranking)
    store.write("mart.geo_summary", geo)
    store.write("mart.state_summary", [{**{k: v for k, v in state_summary.items() if not isinstance(v, (dict, list))},
                                        "detail_json": __import__("json").dumps(state_summary)}])
    store.write("mart.needs_review", [{"measure_id": d["measure_id"], "official_name": d["official_name"]}
                                      for d in review])

    # reporting validation (fail before publishing)
    if len(summary) != len(hospitals):
        raise ValueError("hospital_summary row count does not match core hospital count")

    removed_all = [r for r in store.read("ops.removed_hospital") if r["facility_id"] not in hosp_ids]
    from rb.common.config import load_dataset_config
    hosp_ds = {c.dataset_id for c in load_dataset_config() if c.kind == "hospital_info"}
    latest = max((r.get("source_released") or "" for r in store.read("ops.load_dataset")
                  if r.get("dataset_id") in hosp_ds and r.get("status") == "loaded"), default=None)
    removed = [r for r in removed_all if r["removed_release"] == latest]  # shown for one release (WEB-12)

    import re as _re
    years = {}
    for r in store.read("ops.load_dataset"):
        if r.get("status") == "loaded":
            m = _re.search(r"\((\d{4})\)", r.get("title") or "")
            if m:
                years[r["dataset_id"]] = m.group(1)
    map_counties = []
    geo_by = {g["name"].upper(): g for g in geo if g["geo_level"] == "county"}
    for name, c in cent.items():
        g = geo_by.get(name, {})
        cx = ctx_latest.get(("county", name), {})
        map_counties.append({"fips": c["fips"], "name": counties_geo["counties"][c["fips"]]["name"],
                             "d": counties_geo["counties"][c["fips"]]["d"], "hospitals": g.get("hospitals", 0),
                             "slug": g.get("slug"), "nearest_er_miles": county_er.get(name),
                             "benes": cx.get("benes_total"), "pymt": cx.get("pymt_per_capita_std")})
    for row in summary:
        row["x"], row["y"] = project(counties_geo, row["lat"], row["lon"]) if row["lat"] is not None else (None, None)
    store.write("mart.county_context", ctx)
    from rb.marts.extra import build_extra
    extra = build_extra(store, summary, inpatient, hm_rows, counties_geo, zips)
    extra["svc_year"] = years.get("hosp-svc-area")
    from rb.marts.extra import build_analytics
    extra["analytics"], extra["county_hhi"] = build_analytics(summary, hosp_drg, extra["hospital_apc"],
                                                              extra["county_market"], hm_rows)
    for row in summary:
        a = extra["analytics"].get(row["facility_id"]) or {}
        row.update(ip_price_index=a.get("ip_index"), op_price_index=a.get("op_index"), charge_markup=a.get("markup"),
                   home_county_share=a.get("home_share"))
    extra["op_year"] = years.get("mup-out-apc")
    from rb.marts.trends import build_trends
    extra.update(build_trends(store, summary, hm_rows, finance))
    from rb.marts import features as F
    fin_by_ = {f["facility_id"]: f for f in finance}
    inp_by_ = {r["facility_id"]: r for r in inpatient}
    peers = F.build_peers(summary, fin_by_, inp_by_)
    opp = F.build_opportunity(summary, fin_by_, inp_by_, extra["penalties"], extra["analytics"], extra["county_market"], peers)
    rural_risk, no_er = F.build_rural(summary, fin_by_, inp_by_, trend_by, map_counties)
    lines, tx_lines = F.build_service_lines(hosp_drg)
    store.write("mart.hospital_peer", [{"facility_id": f, "peer_id": p["facility_id"], "rank": i + 1, "distance": p["distance"]}
                                       for f, ps in peers.items() for i, p in enumerate(ps)])
    store.write("mart.opportunity", [{"facility_id": f, **{k: v for k, v in r.items()}} for f, rs in opp.items() for r in rs])
    store.write("mart.rural_risk", [dict(r, signals="; ".join(r["signals"])) for r in rural_risk])
    store.write("mart.service_line", [{"facility_id": f, **r} for f, rs in lines.items() for r in rs])
    post = F.build_post_acute(summary, store.read("core.nursing_home"), store.read("core.home_health"), zips)
    clin = F.clinician_counts(store.read("core.clinician_specialty"))
    extra.update(post_acute=post, clinicians=clin)
    extra.update(peers=peers, opportunity=opp, rural_risk=rural_risk, no_er_counties=no_er, service_lines=lines, tx_lines=tx_lines)
    return {**extra, "runs": store.read("ops.load_run"), "county_context": ctx, "change_log": change_log, "ctx_latest": ctx_latest, "ctx_trend": ctx_trend, "ctx_year": latest_year,
            "map": {"width": counties_geo["width"], "height": counties_geo["height"], "counties": map_counties},
            "finance_trend": trend_by, "inp_year": years.get("mup-inp-prv", "the latest year"), "fin_year": years.get("hcris"),
            "finance": finance, "fin_medians": fin_medians, "inpatient": inpatient, "inp_median": inp_median,
            "drg_summary": drg_summary, "hospital_drg": hosp_drg,
            "footnotes": footnotes, "removed": removed, "hospital_summary": summary, "hospital_measure": hm_rows, "measure_ranking": ranking,
            "geo_summary": geo, "state_summary": state_summary, "last_load": last_load,
            "measure_dim": dim_rows, "needs_review": review}
