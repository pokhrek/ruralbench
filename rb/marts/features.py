"""Peer finder, financial opportunity estimates, rural access and closure risk, and service lines.

Everything here is derived from data already loaded (cost reports, Medicare inpatient data,
quality measures, service area). Each estimate states its assumptions on the page."""
from __future__ import annotations

import math
import statistics
from collections import defaultdict

PEER_N = 10


def _med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def _q(xs, p):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = (len(xs) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def _kind(h):
    if h.get("critical_access"):
        return "cah"
    t = (h.get("hospital_type") or "").lower()
    if "children" in t:
        return "children"
    if "psychiatric" in t:
        return "psych"
    if "acute" in t:
        return "acute"
    return t or "other"


# ---------------------------------------------------------------- peers
def build_peers(summary, fin_by, inp_by):
    """The 10 most similar hospitals of the same kind, by size, rural or urban location, patient
    risk (Medicare case mix proxy) and payer mix. Features are standardised; distance is Euclidean."""
    feats = {}
    for h in summary:
        f = fin_by.get(h["facility_id"]) or {}
        i = inp_by.get(h["facility_id"]) or {}
        beds = h.get("beds") or f.get("beds")
        if not beds:
            continue
        feats[h["facility_id"]] = {
            "kind": _kind(h),
            "v": [math.log(beds), 1.0 if h.get("rural_urban") == "Rural" else 0.0, i.get("avg_risk_score"),
                  f.get("medicare_day_share"), f.get("medicaid_day_share"), math.log((i.get("discharges") or 0) + 1)],
        }
    weights = [2.0, 1.5, 1.0, 1.0, 1.0, 1.0]
    cols = list(zip(*[x["v"] for x in feats.values()]))
    stats = []
    for c in cols:
        vals = [v for v in c if v is not None]
        mu = statistics.mean(vals) if vals else 0
        sd = statistics.pstdev(vals) if len(vals) > 1 else 1
        stats.append((mu, sd or 1))
    z = {fid: [None if v is None else (v - mu) / sd for v, (mu, sd) in zip(x["v"], stats)] for fid, x in feats.items()}
    out = {}
    for fid, a in z.items():
        cands = []
        for oid, b in z.items():
            if oid == fid or feats[oid]["kind"] != feats[fid]["kind"]:
                continue
            d = n = 0.0
            for w, x, y in zip(weights, a, b):
                if x is None or y is None:
                    continue
                d += w * (x - y) ** 2
                n += w
            if n >= 4:  # at least size, location and one more feature in common
                cands.append((math.sqrt(d / n), oid))
        cands.sort()
        out[fid] = [{"facility_id": oid, "distance": round(dd, 3)} for dd, oid in cands[:PEER_N]]
    return out


PEER_METRICS = [  # (column, label, unit, higher is better)
    ("overall_rating_num", "Overall star rating", "stars", True),
    ("recommend_pct", "Patients who would definitely recommend", "percent", True),
    ("readmission_rate", "Hospital-wide readmission rate", "percent", False),
    ("death_rate", "Hospital-wide death rate", "percent", False),
    ("mspb_ratio", "Medicare spending per patient (1.00 = national)", "ratio", False),
    ("operating_margin", "Operating margin", "percent", True),
    ("occupancy_pct", "Bed occupancy", "percent", True),
    ("alos", "Average length of stay, all patients (days)", "days1", False),
    ("cost_per_day", "Inpatient cost per patient day", "money", False),
    ("medicare_payment_per_discharge", "Medicare payment per discharge", "money", None),
    ("ip_price_index", "Medicare inpatient price index", "ratio", None),
    ("home_county_share", "Share of home county's Medicare cases", "percent", True),
]


def peer_values(h, fin):
    fin = fin or {}
    v = {c: h.get(c) for c, *_ in PEER_METRICS}
    v["occupancy_pct"] = fin.get("occupancy_pct")
    td, tdis = fin.get("total_days"), fin.get("total_discharges")
    v["alos"] = round(td / tdis, 2) if td and tdis else None
    v["cost_per_day"] = _cost_per_day(fin)
    return v


def _cost_per_day(fin):
    """Operating expense times the inpatient share of charges, per inpatient day."""
    oe, ic, tc, td = fin.get("operating_expense"), fin.get("inpatient_charges"), fin.get("total_charges"), fin.get("total_days")
    if not (oe and ic and tc and td) or oe <= 0 or td <= 0:
        return None
    return round(oe * min(ic / tc, 1) / td, 0)


# ---------------------------------------------------------------- opportunity
def build_opportunity(summary, fin_by, inp_by, pen_by, analytics, county_market, peers):
    """Yearly dollar opportunity if the hospital reached its peers' median (and top quartile) on
    length of stay, Medicare quality-program penalties and home-county market share."""
    vals = {h["facility_id"]: peer_values(h, fin_by.get(h["facility_id"])) for h in summary}
    out = {}
    for h in summary:
        fid = h["facility_id"]
        fin = fin_by.get(fid) or {}
        inp = inp_by.get(fid) or {}
        pen = pen_by.get(fid) or {}
        ps = [p["facility_id"] for p in peers.get(fid, [])]
        me = vals[fid]
        rows = []
        # 1. length of stay
        alos_p = [vals[p]["alos"] for p in ps]
        if me["alos"] and me["cost_per_day"] and fin.get("total_discharges"):
            med_, top_ = _med(alos_p), _q(alos_p, 0.25)
            dis = fin["total_discharges"]
            f = lambda t: round(max(me["alos"] - t, 0) * dis * me["cost_per_day"]) if t else None
            rows.append({"key": "los", "label": "Shorter length of stay", "now": me["alos"], "unit": "days1",
                         "median": med_, "top": top_, "gross_median": f(med_), "gross_top": f(top_), "variable": True,
                         "basis": f"{dis:,.0f} discharges a year × days saved × {me['cost_per_day']:,.0f} dollars cost per day"})
        # 2. readmissions penalty program (HRRP)
        base = pen.get("base")
        if base and pen.get("hrrp_count"):
            excess = [v - 1 for _, v in pen.get("hrrp_over", [])]
            est = min(0.03, sum(excess) / max(pen["hrrp_count"], 1)) * base if excess else 0
            rows.append({"key": "hrrp", "label": "Readmissions penalty avoided", "now": len(excess), "unit": "conditions",
                         "median": None, "top": None, "gross_median": round(est), "gross_top": round(est), "variable": False,
                         "basis": "Excess readmission ratios above 1.00 averaged over the conditions scored, times Medicare inpatient payments, capped at 3%"})
        # 3. hospital-acquired condition penalty
        if pen.get("hac_penalty"):
            rows.append({"key": "hac", "label": "Hospital-acquired condition penalty avoided", "now": None, "unit": "",
                         "median": None, "top": None, "gross_median": pen["hac_penalty"], "gross_top": pen["hac_penalty"],
                         "variable": False, "basis": "1% of Medicare inpatient payments while in the worst-performing quarter"})
        # 4. home-county market share
        a = analytics.get(fid) or {}
        cm = county_market.get((h.get("county") or "").upper()) or {}
        cases = cm.get("cases")
        share_p = [(analytics.get(p) or {}).get("home_share") for p in ps]
        ppd = inp.get("medicare_payment_per_discharge")
        if a.get("home_share") is not None and cases and ppd:
            med_, top_ = _med(share_p), _q(share_p, 0.75)
            g = lambda t: round(max(t - a["home_share"], 0) / 100 * cases * ppd) if t is not None else None
            rows.append({"key": "share", "label": "Win back home-county Medicare patients", "now": a["home_share"], "unit": "percent",
                         "median": med_, "top": top_, "gross_median": g(med_), "gross_top": g(top_), "variable": True,
                         "basis": f"{cases:,.0f} Medicare cases from the home county × share gained × {ppd:,.0f} dollars Medicare payment per case"})
        out[fid] = rows
    return out


# ---------------------------------------------------------------- rural access and closure risk
def build_rural(summary, fin_by, inp_by, trend_by, map_counties):
    """Closure-risk signals and Rural Emergency Hospital fit for rural and critical access hospitals,
    and counties without a hospital emergency department."""
    hosp = []
    for h in summary:
        rural = h.get("rural_urban") == "Rural" or h.get("critical_access")
        if not rural:
            continue
        fid = h["facility_id"]
        fin = fin_by.get(fid) or {}
        tr = sorted(trend_by.get(fid, []), key=lambda r: r["fy_end"])[-3:]
        neg_years = sum(1 for r in tr if (r.get("operating_margin") or 0) < 0)
        adc = round(fin["total_days"] / 365, 1) if fin.get("total_days") else None
        signals = []
        if len(tr) >= 2 and neg_years >= 2:
            signals.append(f"Operating losses in {neg_years} of the last {len(tr)} fiscal years")
        if fin.get("total_margin") is not None and fin["total_margin"] < 0:
            signals.append("Negative total margin")
        if fin.get("current_ratio") is not None and fin["current_ratio"] < 1:
            signals.append("Current ratio below 1.0")
        if adc is not None and adc < 3:
            signals.append("Fewer than 3 inpatients a day")
        if fin.get("occupancy_pct") is not None and fin["occupancy_pct"] < 20:
            signals.append("Bed occupancy under 20%")
        reh_fit = bool((h.get("beds") or 99) <= 50 and adc is not None and adc < 3 and h.get("emergency_services") == "Yes"
                       and not h.get("rural_emergency"))
        hosp.append({"facility_id": fid, "neg_years": neg_years, "fy_count": len(tr), "adc": adc,
                     "signals": signals, "risk": len(signals), "reh_fit": reh_fit,
                     "margin": fin.get("operating_margin"), "beds": h.get("beds")})
    hosp.sort(key=lambda r: (-r["risk"], r["margin"] if r["margin"] is not None else 0))
    no_er = sorted([c for c in map_counties if c.get("nearest_er_miles") is not None and not c.get("hospitals")],
                   key=lambda c: -(c["nearest_er_miles"] or 0))
    return hosp, no_er


# ---------------------------------------------------------------- service lines
# Major diagnostic categories from MS-DRG ranges (CMS MS-DRG v41 definitions), grouped into service lines.
_RANGES = [
    (1, 17, "Transplants and trach"), (20, 103, "Neurology and neurosurgery"), (113, 125, "Ophthalmology and ENT"),
    (129, 159, "Ophthalmology and ENT"), (163, 208, "Pulmonary"), (215, 316, "Cardiology and cardiac surgery"),
    (326, 395, "Digestive and general surgery"), (405, 446, "Hepatobiliary and pancreas"),
    (453, 566, "Orthopedics and spine"), (570, 607, "Skin and breast"), (614, 645, "Endocrine and metabolic"),
    (652, 700, "Kidney and urology"), (707, 730, "Men's health"), (734, 761, "Women's health"),
    (768, 833, "Obstetrics and newborns"), (783, 795, "Obstetrics and newborns"), (799, 816, "Blood and immunology"),
    (820, 849, "Oncology"), (853, 872, "Infectious disease and sepsis"), (876, 887, "Behavioral health"),
    (894, 897, "Behavioral health"), (901, 923, "Trauma and injury"), (927, 935, "Burns"),
    (939, 951, "Other"), (955, 965, "Trauma and injury"), (969, 977, "Infectious disease and sepsis"),
    (981, 989, "Other"),
]


def service_line(drg_code) -> str:
    try:
        n = int(drg_code)
    except (TypeError, ValueError):
        return "Other"
    for lo, hi, name in _RANGES:
        if lo <= n <= hi:
            return name
    return "Other"


def build_service_lines(hosp_drg, util_years_drg=None):
    """Medicare discharges and payments by service line for each hospital, with each line's share of
    the hospital's volume and of Texas volume."""
    per = defaultdict(lambda: defaultdict(lambda: {"discharges": 0.0, "payment": 0.0, "drgs": 0}))
    tx = defaultdict(float)
    for r in hosp_drg:
        sl = service_line(r["drg_code"])
        d = r.get("discharges") or 0
        p = per[r["facility_id"]][sl]
        p["discharges"] += d
        p["payment"] += d * (r.get("avg_medicare_payment") or 0)
        p["drgs"] += 1
        tx[sl] += d
    out = {}
    for fid, lines in per.items():
        tot = sum(v["discharges"] for v in lines.values()) or 1
        rows = [{"line": k, "discharges": v["discharges"], "payment": round(v["payment"]), "drgs": v["drgs"],
                 "pct": round(v["discharges"] / tot * 100, 1), "tx_share": round(v["discharges"] / tx[k] * 100, 2) if tx[k] else None}
                for k, v in lines.items()]
        rows.sort(key=lambda r: -r["discharges"])
        out[fid] = rows
    tx_rows = sorted([{"line": k, "discharges": v} for k, v in tx.items()], key=lambda r: -r["discharges"])
    return out, tx_rows


# ---------------------------------------------------------------- post-acute care nearby
def _miles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def build_post_acute(summary, nursing, home_health, zips, radius=25):
    """Nursing homes and home health agencies within `radius` straight-line miles of each hospital,
    with CMS star ratings. CMS publishes no hospital-to-nursing-home referral data, so this is
    proximity only."""
    hh = []
    for a in home_health:
        z = zips.get(a.get("zip"))
        if z:
            hh.append((z, a))
    nh = [(( n["lat"], n["lon"]), n) for n in nursing if n.get("lat") is not None and n.get("lon") is not None]
    out = {}
    for h in summary:
        if h.get("lat") is None:
            continue
        p = (h["lat"], h["lon"])
        near_nh = sorted([dict(n, miles=round(_miles(p, q), 1)) for q, n in nh if abs(q[0] - p[0]) < 0.5 and _miles(p, q) <= radius],
                         key=lambda n: n["miles"])
        near_hh = sorted([dict(a, miles=round(_miles(p, q), 1)) for q, a in hh if abs(q[0] - p[0]) < 0.5 and _miles(p, q) <= radius],
                         key=lambda a: (-(a.get("stars") or 0), a["miles"]))
        rated = [n["overall"] for n in near_nh if n.get("overall")]
        out[h["facility_id"]] = {
            "nh": near_nh[:10], "nh_count": len(near_nh), "nh_avg": round(sum(rated) / len(rated), 1) if rated else None,
            "nh_4plus": sum(1 for r in rated if r >= 4), "nh_beds": sum(n.get("beds") or 0 for n in near_nh),
            "hh": near_hh[:10], "hh_count": len(near_hh),
            "hh_avg": round(statistics.mean([a["stars"] for a in near_hh if a.get("stars")]), 1) if any(a.get("stars") for a in near_hh) else None}
    return out


def clinician_counts(rows):
    out = defaultdict(dict)
    for r in rows:
        out[r["facility_id"]][r["specialty"]] = r["clinicians"]
    return out
