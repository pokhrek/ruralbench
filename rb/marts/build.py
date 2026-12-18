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
]
SUBJECT_TO_DOMAIN = {"experience": "experience", "readmissions": "readmissions", "deaths": "deaths",
                     "infections": "infections", "timely": "timely", "spending": "spending"}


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

    # measure_ranking (shown measures with numeric values, ordered)
    ranking = sorted(
        [{k: r[k] for k in ("measure_id", "plain_name", "domain", "facility_id", "value_num", "value_text",
                            "tx_rank", "tx_ranked_count", "tx_percentile", "compared_to_national")}
         for r in hm_rows if r["show_on_page"] and r["facility_id"] in hosp_ids],
        key=lambda r: (r["measure_id"], r["tx_rank"] if r["tx_rank"] is not None else 10**9))

    # geo_summary
    geo = []
    for level, key in (("county", "county"), ("city", "city")):
        groups = defaultdict(list)
        for s in summary:
            groups[s[key] or "Unknown"].append(s)
        for name, hs in sorted(groups.items()):
            rated = [h["overall_rating_num"] for h in hs if h["overall_rating_num"] is not None]
            geo.append({"geo_level": level, "name": name, "slug": slugify(name), "hospitals": len(hs),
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

    return {"footnotes": footnotes, "removed": removed, "hospital_summary": summary, "hospital_measure": hm_rows, "measure_ranking": ranking,
            "geo_summary": geo, "state_summary": state_summary, "last_load": last_load,
            "measure_dim": dim_rows, "needs_review": review}
