"""Time periods and trends: which period each source covers, quarterly quality history, and
year-by-year Medicare utilisation and prices.

CMS publishes hospital quality results quarterly (each value covers a rolling 12 to 36 month
collection period) and Medicare utilisation once a year by calendar year. No CMS hospital
dataset is monthly, so the site offers quarter-to-quarter and year-to-year comparisons only."""
from __future__ import annotations

import re
import statistics
from collections import defaultdict

# measures drawn as small trend charts on hospital pages, in this order (first 8 with enough data)
TREND_MEASURES = ["STAR_OVERALL", "H_STAR_RATING", "H_RECMND_DY", "Hybrid_HWR", "Hybrid_HWM", "MORT_30_HF",
                  "MORT_30_PN", "READM_30_HF_HRRP", "PSI_90", "SEP_1", "HAI_1_SIR", "HAI_2_SIR", "OP_18b",
                  "EDAC_30_HF", "VBP_TPS", "HAC_TOTAL", "MSPB-1"]
# measures with a Texas trend on the leaders page
TX_TREND_MEASURES = ["STAR_OVERALL", "H_STAR_RATING", "H_RECMND_DY", "MORT_30_HF", "PSI_90", "SEP_1",
                     "HAI_1_SIR", "OP_18b"]
STAR_META = {"plain_name": "Overall star rating", "unit": "stars", "higher_is_better": True, "domain": "overall",
             "display_order": 0}


def _years(store) -> dict[str, str]:
    out = {}
    for r in store.read("ops.load_dataset"):
        if r.get("status") == "loaded":
            m = re.search(r"\((\d{4})\)", r.get("title") or "")
            if m:
                out[r["dataset_id"]] = m.group(1)
    return out


def _released(store) -> dict[str, dict]:
    out = {}
    for r in store.read("ops.load_dataset"):
        if r.get("status") == "loaded":
            out[r["dataset_id"]] = r
    return out


def _med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def _num_text(v) -> str:
    return str(int(v)) if float(v).is_integer() else str(v)


def _avg(xs, unit):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    # star ratings are whole numbers, so a median barely moves; the average shows the change
    return round(sum(xs) / len(xs), 2) if unit == "stars" else statistics.median(xs)


def _pct(new, old):
    if new is None or old in (None, 0):
        return None
    return round((new - old) / abs(old) * 100, 1)


def _utilisation(store, summary, years):
    """Per hospital and year: Medicare inpatient discharges and payments, outpatient services and payments."""
    hs = {h["facility_id"] for h in summary}
    by = defaultdict(dict)  # fid -> year -> row

    def slot(fid, year):
        return by[fid].setdefault(year, {"year": year, "discharges": None, "medicare_payment": None,
                                         "pay_per_discharge": None, "op_services": None, "op_payment": None})

    cur_ip = years.get("mup-inp-prv")
    for src, rows in (("mup-inp-prv", store.read("core.inpatient_summary")), (None, store.read("core.inpatient_history"))):
        for r in rows:
            y = cur_ip if src else years.get(r.get("source_dataset"))
            if not y or r["facility_id"] not in hs:
                continue
            s = slot(r["facility_id"], y)
            s["discharges"], s["medicare_payment"] = r.get("discharges"), r.get("medicare_payment")
            s["pay_per_discharge"] = r.get("medicare_payment_per_discharge")
    cur_op = years.get("mup-out-apc")
    op = defaultdict(lambda: [0.0, 0.0])
    for src, rows in (("cur", store.read("core.outpatient_result")), (None, store.read("core.outpatient_history"))):
        for r in rows:
            y = cur_op if src else years.get(r.get("source_dataset"))
            if not y or r["facility_id"] not in hs or not r.get("services"):
                continue
            a = op[(r["facility_id"], y)]
            a[0] += r["services"]
            a[1] += r["services"] * (r.get("avg_medicare_payment") or 0)
    for (fid, y), (n, pay) in op.items():
        s = slot(fid, y)
        s["op_services"], s["op_payment"] = n, round(pay, 2)
    out = {}
    for fid, ys in by.items():
        rows = [ys[y] for y in sorted(ys)]
        for prev, cur in zip([None] + rows, rows):
            cur["discharges_chg"] = _pct(cur["discharges"], prev and prev["discharges"])
            cur["ppd_chg"] = _pct(cur["pay_per_discharge"], prev and prev["pay_per_discharge"])
            cur["op_services_chg"] = _pct(cur["op_services"], prev and prev["op_services"])
        out[fid] = rows
    # Texas totals by year (hospitals CMS reported that year)
    tx = defaultdict(lambda: {"hospitals": 0, "discharges": 0.0, "medicare_payment": 0.0, "op_services": 0.0,
                              "op_payment": 0.0, "ppd": []})
    for fid, rows in out.items():
        for r in rows:
            t = tx[r["year"]]
            if r["discharges"]:
                t["hospitals"] += 1
                t["discharges"] += r["discharges"]
                t["medicare_payment"] += r["medicare_payment"] or 0
                t["ppd"].append(r["pay_per_discharge"])
            t["op_services"] += r["op_services"] or 0
            t["op_payment"] += r["op_payment"] or 0
    tx_rows = []
    for y in sorted(tx):
        t = tx[y]
        tx_rows.append({"year": y, "hospitals": t["hospitals"], "discharges": t["discharges"],
                        "medicare_payment": t["medicare_payment"], "median_ppd": _med(t["ppd"]),
                        "op_services": t["op_services"] or None, "op_payment": t["op_payment"] or None})
    for prev, cur in zip([None] + tx_rows, tx_rows):
        cur["discharges_chg"] = _pct(cur["discharges"], prev and prev["discharges"])
        cur["payment_chg"] = _pct(cur["medicare_payment"], prev and prev["medicare_payment"])
        cur["ppd_chg"] = _pct(cur["median_ppd"], prev and prev["median_ppd"])
        cur["op_services_chg"] = _pct(cur["op_services"], prev and prev["op_services"])
    return out, tx_rows


def _drg_years(store, summary, years):
    """Texas median Medicare payment per DRG by year, and each hospital's own payment by year."""
    hs = {h["facility_id"] for h in summary}
    cur = years.get("mup-inp-drg")
    pays = defaultdict(lambda: defaultdict(list))  # drg -> year -> payments
    disc = defaultdict(lambda: defaultdict(float))
    hosp = defaultdict(dict)  # (fid, drg) -> year -> avg payment
    for src, rows in (("cur", store.read("core.drg_result")), (None, store.read("core.drg_history"))):
        for r in rows:
            y = cur if src else years.get(r.get("source_dataset"))
            if not y or r["facility_id"] not in hs or r.get("avg_medicare_payment") is None:
                continue
            pays[r["drg_code"]][y].append(r["avg_medicare_payment"])
            disc[r["drg_code"]][y] += r.get("discharges") or 0
            hosp[(r["facility_id"], r["drg_code"])][y] = r["avg_medicare_payment"]
    out = {}
    for code, ys in pays.items():
        rows = [{"year": y, "hospitals": len(ys[y]), "discharges": disc[code][y], "median_payment": _med(ys[y])}
                for y in sorted(ys)]
        for prev, c in zip([None] + rows, rows):
            c["chg"] = _pct(c["median_payment"], prev and prev["median_payment"])
        out[code] = rows
    return out, hosp


def _quality(store, summary, hm_rows, released):
    """Quarterly history per hospital, with the current release appended."""
    hs = {h["facility_id"] for h in summary}
    meta = {}
    for r in hm_rows:
        meta.setdefault(r["measure_id"], {k: r.get(k) for k in ("plain_name", "unit", "higher_is_better", "domain",
                                                                 "display_order", "show_on_page")})
    meta["STAR_OVERALL"] = dict(STAR_META, show_on_page=True)
    cur_rel = (released.get("xubh-q36u") or {}).get("source_released") or "current"
    hist = [r for r in store.read("core.quality_history") if r["facility_id"] in hs and r["release"] < cur_rel]
    for r in hm_rows:
        if r["facility_id"] in hs and r.get("show_on_page"):
            hist.append({"release": cur_rel, "facility_id": r["facility_id"], "measure_id": r["measure_id"],
                         "value_text": r.get("value_text"), "value_num": r.get("value_num"),
                         "period_start": r.get("period_start"), "period_end": r.get("period_end")})
    for h in summary:
        hist.append({"release": cur_rel, "facility_id": h["facility_id"], "measure_id": "STAR_OVERALL",
                     "value_text": h.get("overall_rating"), "value_num": h.get("overall_rating_num"),
                     "period_start": None, "period_end": None})
    releases = sorted({r["release"] for r in hist})
    ridx = {r: i for i, r in enumerate(releases)}
    per = defaultdict(lambda: defaultdict(list))
    for r in hist:
        if r["measure_id"] in meta:
            per[r["facility_id"]][r["measure_id"]].append(r)
    api, spark = {}, {}
    tx_vals = defaultdict(lambda: defaultdict(list))  # measure -> release -> values
    for fid, ms in per.items():
        vals = {}
        series = []
        for m, rows in ms.items():
            rows.sort(key=lambda r: r["release"])
            # keep an entry only when the value or its period changed; the page uses the latest entry at or
            # before the release a visitor picks
            comp, last = [], None
            for r in rows:
                key = (r["value_text"], r["value_num"], r["period_start"], r["period_end"])
                if key != last:
                    t = r["value_text"]
                    comp.append([ridx[r["release"]], None if t is not None and r["value_num"] is not None
                                 and _num_text(r["value_num"]) == t.strip() else t, r["value_num"],
                                 r["period_start"], r["period_end"]])
                    last = key
            vals[m] = comp
            for r in rows:
                if r["value_num"] is not None:
                    tx_vals[m][r["release"]].append(r["value_num"])
            # one point per collection period (CMS often repeats a period across releases)
            pts = {}
            for r in rows:
                if r["value_num"] is None:
                    continue
                key = r["period_end"] or r["release"]
                pts[key] = (r["value_num"], r["release"], r["period_start"], r["period_end"])
            if m in TREND_MEASURES and len(pts) >= 3:
                series.append({"measure_id": m, **meta[m], "points": [
                    {"x": k, "v": v, "release": rel, "ps": ps, "pe": pe} for k, (v, rel, ps, pe) in sorted(pts.items())]})
        series.sort(key=lambda s: TREND_MEASURES.index(s["measure_id"]))
        spark[fid] = series[:8]
        api[fid] = {"releases": releases, "values": vals}
    tx_q = []
    for m in TX_TREND_MEASURES:
        if m not in meta:
            continue
        pts = [{"release": rel, "median": _avg(tx_vals[m].get(rel, []), meta[m].get("unit")), "n": len(tx_vals[m].get(rel, []))}
               for rel in releases if len(tx_vals[m].get(rel, [])) >= 20]
        if len(pts) >= 3:
            extra = {}
            if m == "STAR_OVERALL":
                for p in pts:
                    vs = tx_vals[m][p["release"]]
                    p["share_4_5"] = round(sum(1 for v in vs if v >= 4) / len(vs) * 100, 1)
                p_first = pts[0]
                extra = {"first": p_first}
            tx_q.append({"measure_id": m, **meta[m], "points": pts, **extra})
    # Texas median per measure for each release, for the dashed reference line on hospital charts
    tx_med = {m: {rel: _avg(v, (meta.get(m) or {}).get("unit")) for rel, v in rels.items() if len(v) >= 20} for m, rels in tx_vals.items()}
    for fid, series in spark.items():
        for s in series:
            for p in s["points"]:
                p["tx"] = tx_med.get(s["measure_id"], {}).get(p["release"])
    return api, spark, tx_q, releases, meta


def _periods(store, hm_rows, finance, years, released, releases, util_years):
    """One row per source: what period the figures cover and when CMS released them."""
    dom = defaultdict(lambda: defaultdict(int))
    for r in hm_rows:
        if r.get("show_on_page") and r.get("period_start") and r.get("period_end"):
            dom[r["domain"]][(r["period_start"], r["period_end"])] += 1
    from rb.marts.build import DOMAINS
    rel = lambda d: (released.get(d) or {}).get("source_released")
    out = []
    for key, label in DOMAINS:
        if key not in dom:
            continue
        pairs = dom[key]
        lo = min(p[0] for p in pairs)
        hi = max(p[1] for p in pairs)
        out.append({"key": key, "source": label, "kind": "quality", "start": lo, "end": hi,
                    "cadence": "Updated quarterly; each measure covers a 12 to 36 month period",
                    "released": rel("xubh-q36u")})
    out.insert(0, {"key": "overall", "source": "Overall star rating", "kind": "quality", "start": None, "end": None,
                   "cadence": "Updated about once a year from the measures in that release", "released": rel("xubh-q36u")})
    fy = [f["fiscal_year_end"] for f in finance if f.get("fiscal_year_end")]
    fb = [f["fiscal_year_begin"] for f in finance if f.get("fiscal_year_begin")]
    if fy:
        out.append({"key": "finance", "source": "Cost reports (finances)", "kind": "annual", "start": min(fb) if fb else None,
                    "end": max(fy), "cadence": "Each hospital's own fiscal year; filed once a year", "released": rel("hcris")})
    for did, key, label in (("mup-inp-prv", "inpatient", "Medicare inpatient stays and DRG prices"),
                            ("mup-out-apc", "outpatient", "Medicare outpatient services"),
                            ("hosp-svc-area", "market", "Patient origin (service area)"),
                            ("mgv-county", "county", "County Medicare spending")):
        y = years.get(did)
        if y:
            out.append({"key": key, "source": label, "kind": "annual", "start": f"{y}-01-01", "end": f"{y}-12-31",
                        "cadence": "Calendar year, published once a year", "released": rel(did)})
    for did, key, label in (("pos-qies", "pos", "Services and staffing (Provider of Services)"),
                            ("hosp-enroll", "ownership", "Enrollment and ownership"),
                            ("hosp-chow", "sales", "Changes of ownership"),
                            ("hpt-enforce", "hpt", "Price transparency enforcement")):
        if rel(did):
            out.append({"key": key, "source": label, "kind": "asof", "start": None, "end": rel(did),
                        "cadence": "Snapshot as of the release date", "released": rel(did)})
    hist = {"quality_releases": [releases[0], releases[-1]] if releases else None,
            "years": sorted({r["year"] for rows in util_years.values() for r in rows}),
            "finance_years": sorted({f["fy_end"][:4] for f in store.read("mart.finance_trend") if f.get("fy_end")})}
    return out, hist


def build_trends(store, summary, hm_rows, finance) -> dict:
    years, released = _years(store), _released(store)
    util, tx_util = _utilisation(store, summary, years)
    drg_years, hosp_drg_years = _drg_years(store, summary, years)
    api, spark, tx_q, releases, meta = _quality(store, summary, hm_rows, released)
    periods, hist = _periods(store, hm_rows, finance, years, released, releases, util)
    store.write("mart.utilisation_year", [{"facility_id": f, **r} for f, rows in util.items() for r in rows])
    store.write("mart.state_utilisation_year", tx_util)
    store.write("mart.drg_year", [{"drg_code": c, **r} for c, rows in drg_years.items() for r in rows])
    store.write("mart.data_period", periods)
    return {"util_years": util, "tx_util": tx_util, "drg_years": drg_years, "hosp_drg_years": hosp_drg_years,
            "quality_api": api, "quality_spark": spark, "tx_quality": tx_q, "releases": releases,
            "history_meta": meta, "data_periods": periods, "history_span": hist}
