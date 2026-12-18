"""Benchmark report: a hospital against its peer group (bed size x rural/urban) and Texas."""
from __future__ import annotations

from collections import defaultdict

# (group, column, label, unit, higher_is_better or None when neither direction is better)
CARD = [
    ("Quality and experience", "overall_rating_num", "Overall star rating", "", True),
    ("Quality and experience", "patient_star", "Patient survey star rating", "", True),
    ("Quality and experience", "recommend_pct", "Patients who would definitely recommend", "percent", True),
    ("Quality and experience", "readmission_rate", "Hospital-wide readmission rate", "percent", False),
    ("Quality and experience", "death_rate", "Hospital-wide death rate", "percent", False),
    ("Quality and experience", "mspb_ratio", "Medicare spending per patient (1.00 = national)", "ratio", False),
    ("Finances", "operating_margin", "Operating margin", "percent", True),
    ("Finances", "total_margin", "Total margin", "percent", True),
    ("Finances", "current_ratio", "Current ratio", "ratio", True),
    ("Finances", "occupancy_pct", "Bed occupancy", "percent", True),
    ("Finances", "uncompensated_care_pct", "Uncompensated care as a share of costs", "percent", None),
    ("Finances", "medicare_day_share", "Inpatient days paid by Medicare", "percent", None),
    ("Finances", "medicaid_day_share", "Inpatient days paid by Medicaid", "percent", None),
    ("Finances", "net_patient_revenue", "Net patient revenue", "money", None),
    ("Finances", "revenue_per_fte", "Net patient revenue per employee (FTE)", "money", True),
    ("Medicare volume", "medicare_discharges", "Medicare discharges", "", None),
    ("Medicare volume", "medicare_payment_per_discharge", "Medicare payment per discharge", "money", None),
]


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def values(h, fin):
    v = {c: h.get(c) for _, c, *_ in CARD}
    fin = fin or {}
    for c in ("operating_margin", "total_margin", "days_cash_on_hand", "current_ratio", "occupancy_pct",
              "uncompensated_care_pct", "medicare_day_share", "medicaid_day_share", "net_patient_revenue"):
        v[c] = fin.get(c)
    npr, fte = fin.get("net_patient_revenue"), fin.get("fte_employees")
    v["revenue_per_fte"] = npr / fte if npr and fte and fte > 0 and npr > 0 else None
    return v


def medians(summary, fin_by):
    by_peer = defaultdict(list)
    allv = []
    for h in summary:
        v = values(h, fin_by.get(h["facility_id"]))
        by_peer[h.get("peer_group")].append(v)
        allv.append(v)
    cols = [c for _, c, *_ in CARD]
    med = {g: {c: _median(r[c] for r in rs) for c in cols} | {"_n": len(rs)} for g, rs in by_peer.items()}
    tx = {c: _median(r[c] for r in allv) for c in cols}
    return med, tx


def _fmt(v, unit):
    from rb.site.charts import fmt, money
    return money(v) if unit == "money" else fmt(v, unit)


def card(h, fin, peer, tx):
    v = values(h, fin)
    groups, notes = defaultdict(list), []
    for g, c, label, unit, hib in CARD:
        x, p = v[c], peer.get(c)
        verdict, cls = "", ""
        if x is not None and p is not None and hib is not None:
            gap = x - p
            tol = 1.0 if unit == "percent" else (abs(p) * 0.05 or 0.01)
            if abs(gap) <= tol:
                verdict, cls = "Similar", ""
            elif (gap > 0) == hib:
                verdict, cls = "Better", "better"
            else:
                verdict, cls = "Worse", "worse"
            if cls:
                notes.append((cls, abs(gap) / (abs(p) or 1),
                              f"{label}: {_fmt(x, unit)} against a peer median of {_fmt(p, unit)}."))
        groups[g].append({"label": label, "unit": unit, "v": x, "peer": p, "tx": tx.get(c), "verdict": verdict, "cls": cls})
    worse = sorted([n for n in notes if n[0] == "worse"], key=lambda n: -n[1])[:5]
    better = sorted([n for n in notes if n[0] == "better"], key=lambda n: -n[1])[:3]
    return list(groups.items()), [(k, t) for k, _, t in worse + better]
