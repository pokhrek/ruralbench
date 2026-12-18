"""Ownership, market share, outpatient prices, services and staffing, price-transparency
enforcement and Medicare penalty estimates. All from public CMS files; owners are
organisations only (individual owners are never published)."""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from rb.common.parse import slugify

OWNER_ROLES = {
    "5% OR GREATER DIRECT OWNERSHIP INTEREST": "Direct owner",
    "5% OR GREATER INDIRECT OWNERSHIP INTEREST": "Indirect owner",
    "OPERATIONAL/MANAGERIAL CONTROL": "Operator or manager",
    "GENERAL PARTNERSHIP INTEREST": "General partner",
    "LIMITED PARTNERSHIP INTEREST": "Limited partner",
}
_SUFFIX = re.compile(r"\b(INC|INCORPORATED|LLC|L L C|LP|L P|LLP|CORP|CORPORATION|CO|COMPANY|LTD|PLLC|PC|THE)\b")


def norm_name(s: str | None) -> str:
    s = re.sub(r"[^A-Z0-9 ]", " ", (s or "").upper())
    s = _SUFFIX.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


# ---------------------------------------------------------------- geography
def _rings(d: str):
    for part in d.split("M")[1:]:
        pts = [tuple(map(float, p.split(","))) for p in part.replace("Z", "").split("L") if "," in p]
        if len(pts) > 2:
            yield pts


def _inside(x, y, ring):
    c = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def zip_to_county(counties_geo: dict, zips: dict) -> dict[str, str]:
    """ZIP centroid -> county name, by testing the point against each county outline."""
    from rb.marts.build import project
    polys = [(c["name"], list(_rings(c["d"]))) for c in counties_geo["counties"].values()]
    boxes = []
    for name, rings in polys:
        xs = [p[0] for r in rings for p in r]
        ys = [p[1] for r in rings for p in r]
        boxes.append((name, rings, min(xs), max(xs), min(ys), max(ys)))
    out = {}
    for z, (lat, lon) in zips.items():
        x, y = project(counties_geo, lat, lon)
        for name, rings, x0, x1, y0, y1 in boxes:
            if x0 <= x <= x1 and y0 <= y <= y1 and any(_inside(x, y, r) for r in rings):
                out[z] = name
                break
    return out


# ---------------------------------------------------------------- ownership
def build_ownership(store, summary):
    hs = {h["facility_id"]: h for h in summary}
    enr = [e for e in store.read("core.hospital_enrollment") if e.get("facility_id") in hs]
    by_eid = {e["enrollment_id"]: e for e in enr}
    owners = defaultdict(dict)
    for o in store.read("core.hospital_owner"):
        e = by_eid.get(o["enrollment_id"])
        if not e or o.get("role") not in OWNER_ROLES or not o.get("owner_name"):
            continue
        key = norm_name(o["owner_name"])
        cur = owners[e["facility_id"]].get(key)
        row = {"key": key, "name": o["owner_name"], "dba": o.get("owner_dba") or None, "role": OWNER_ROLES[o["role"]],
               "pct": o.get("pct"), "since": o.get("since"), "types": o.get("owner_types"),
               "city": o.get("owner_city"), "state": o.get("owner_state")}
        if not cur or list(OWNER_ROLES.values()).index(row["role"]) < list(OWNER_ROLES.values()).index(cur["role"]):
            owners[e["facility_id"]][key] = row
    # systems: an organisation with an ownership or control role at two or more Texas hospitals
    members = defaultdict(set)
    names = defaultdict(Counter)
    types = defaultdict(set)
    for fid, os_ in owners.items():
        for k, o in os_.items():
            members[k].add(fid)
            names[k][o["name"]] += 1
            for t in (o["types"] or "").split(", "):
                if t:
                    types[k].add(t)
    cand = {k: v for k, v in members.items() if len(v) >= 2}
    # A chain shows up as several holding companies owning overlapping sets of hospitals. Walk from the
    # largest down; a company whose hospitals mostly (60%+) sit inside a bigger group joins that group.
    groups = []
    for k, v in sorted(cand.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        home = next((g for g in groups if len(v & g["core"]) >= 0.6 * len(v)), None)
        if home:
            if v <= home["core"]:  # same chain; a partner that only overlaps is not renamed into it
                home["keys"].append(k)
        else:
            groups.append({"core": set(v), "keys": [k]})
    systems = []
    for g in groups:
        top = max(len(members[k]) for k in g["keys"])
        pool = [k for k in g["keys"] if len(members[k]) >= 0.8 * top]
        k = sorted(pool, key=lambda k: (not re.search(r"HEALTH(CARE)?( SYSTEM)?$", k), "Chain home office" not in types[k],
                                              -len(members[k]), len(k)))[0]
        fset = g["core"]
        name = names[k].most_common(1)[0][0]
        hl = [hs[f] for f in fset]
        rated = [h["overall_rating_num"] for h in hl if h.get("overall_rating_num") is not None]
        systems.append({"key": k, "name": name, "slug": slugify(name), "facility_ids": sorted(fset),
                        "hospitals": len(fset), "beds": sum(h.get("beds") or 0 for h in hl) or None,
                        "avg_stars": round(sum(rated) / len(rated), 2) if rated else None,
                        "median_margin": _median(h.get("operating_margin") for h in hl),
                        "net_patient_revenue": sum(h.get("net_patient_revenue") or 0 for h in hl) or None,
                        "rural": sum(1 for h in hl if h.get("rural_urban") == "Rural"),
                        "types": ", ".join(sorted(types[k])) or None,
                        "aka": sorted({names[x].most_common(1)[0][0] for x in g["keys"] if x != k})})
    systems.sort(key=lambda s: (-s["hospitals"], s["name"]))
    seen = set()
    for s in systems:  # unique slugs
        while s["slug"] in seen:
            s["slug"] += "-2"
        seen.add(s["slug"])
    sys_of = defaultdict(list)
    for s in systems:
        for f in s["facility_ids"]:
            sys_of[f].append(s)
    per = {}
    for fid in hs:
        e = next((x for x in enr if x["facility_id"] == fid), None)
        os_ = sorted(owners.get(fid, {}).values(), key=lambda o: (list(OWNER_ROLES.values()).index(o["role"]), o["name"]))
        parent = max(sys_of.get(fid, []), key=lambda s: s["hospitals"], default=None)
        per[fid] = {"enrollment": e, "owners": os_, "system": parent, "systems": sys_of.get(fid, []), "sales": []}
    # changes of ownership involving Texas hospitals
    sales = []
    for c in store.read("core.ownership_change"):
        sales.append({**c, "buyer_h": hs.get(c.get("buyer_ccn")), "seller_h": hs.get(c.get("seller_ccn"))})
    sales.sort(key=lambda c: c.get("effective_date") or "", reverse=True)
    for c in sales:
        for f in {c.get("buyer_ccn"), c.get("seller_ccn")}:
            if f in per:
                per[f]["sales"].append(c)
    return per, systems, sales


# ---------------------------------------------------------------- market share
def build_market(store, summary, zip_county):
    hs = {h["facility_id"]: h for h in summary}
    rows = [r for r in store.read("core.service_area") if r["facility_id"] in hs and r.get("cases")]
    by_h = defaultdict(list)
    county_tot = Counter()
    county_h = defaultdict(Counter)
    for r in rows:
        c = zip_county.get(r["zip"]) or "Outside Texas"
        by_h[r["facility_id"]].append((r["zip"], c, r["cases"]))
        county_tot[c] += r["cases"]
        county_h[c][r["facility_id"]] += r["cases"]
    per = {}
    for fid, zs in by_h.items():
        tot = sum(z[2] for z in zs)
        cc = Counter()
        for _, c, n in zs:
            cc[c] += n
        zs.sort(key=lambda z: -z[2])
        cum, psa = 0, []
        for z in zs:  # primary service area: ZIPs that make up 75% of reported cases
            if cum >= 0.75 * tot:
                break
            psa.append(z[0])
            cum += z[2]
        home = (hs[fid].get("county") or "").upper()
        per[fid] = {"cases": tot, "zips": [{"zip": z, "county": c, "cases": n, "pct": 100 * n / tot} for z, c, n in zs[:10]],
                    "psa_zips": len(psa), "home_pct": 100 * sum(n for c, n in cc.items() if c.upper() == home) / tot if tot else None,
                    "counties": [{"county": c, "slug": slugify(c), "cases": n, "pct_of_hospital": 100 * n / tot,
                                  "share": 100 * n / county_tot[c] if county_tot[c] else None}
                                 for c, n in cc.most_common(8)]}
    county = {}
    for c, tot in county_tot.items():
        local = sum(n for f, n in county_h[c].items() if (hs[f].get("county") or "").upper() == c.upper())
        county[c.upper()] = {"cases": tot, "stay_pct": 100 * local / tot if tot else None,
                             "hospitals": [{"h": hs[f], "cases": n, "share": 100 * n / tot}
                                           for f, n in county_h[c].most_common(10)]}
    return per, county


# ---------------------------------------------------------------- outpatient (APC)
def build_outpatient(store, summary):
    hs = {h["facility_id"]: h for h in summary}
    rows = [r for r in store.read("core.outpatient_result") if r["facility_id"] in hs]
    by = defaultdict(list)
    for r in rows:
        by[r["apc_code"]].append(r)
    out, med = [], {}
    for code, rs in by.items():
        med[code] = _median(r["avg_medicare_payment"] for r in rs)
        out.append({"apc_code": code, "apc_desc": rs[0]["apc_desc"], "hospitals": len(rs),
                    "services": sum(r["services"] or 0 for r in rs), "median_medicare_payment": med[code],
                    "median_charges": _median(r["avg_charges"] for r in rs), "slug": slugify(f"{code} {rs[0]['apc_desc']}")})
    out.sort(key=lambda r: -r["services"])
    hosp = [{**r, "tx_median_medicare_payment": med.get(r["apc_code"])} for r in rows]
    return out, hosp


# ---------------------------------------------------------------- price-transparency enforcement
def _tokens(s):
    return set(norm_name(s).replace("HOSPITAL", " ").replace("MEDICAL CENTER", " ").split()) - {"OF", "AND", "AT", "THE"}


def build_hpt(store, summary):
    by_city = defaultdict(list)
    for h in summary:
        by_city[(h.get("city") or "").upper()].append(h)
    acts = []
    for a in store.read("core.hpt_enforcement"):
        best, score = None, 0.0
        num = re.match(r"\s*(\d+)", a.get("address") or "")
        for h in by_city.get((a.get("city") or "").upper(), []):
            t1, t2 = _tokens(a.get("hosp_name")), _tokens(h["name"])
            s = len(t1 & t2) / max(1, len(t1 | t2))
            hn = re.match(r"\s*(\d+)", h.get("address") or "")
            if num and hn and num.group(1) == hn.group(1):
                s += 0.5
            if s > score:
                best, score = h, s
        acts.append({**a, "h": best if score >= 0.5 else None})
    acts.sort(key=lambda a: (a.get("action_date") or "", a.get("case_id") or ""), reverse=True)
    per = defaultdict(list)
    for a in acts:
        if a["h"]:
            per[a["h"]["facility_id"]].append(a)
    return per, acts


# ---------------------------------------------------------------- penalties
def build_penalties(summary, inpatient, hm_rows):
    """Program percentages applied to the hospital's Medicare fee-for-service inpatient payments
    (Medicare Inpatient Hospitals by Provider). Cost-report DRG amounts are blank for Texas."""
    inp = {r["facility_id"]: r for r in inpatient}
    ms = defaultdict(dict)
    for r in hm_rows:
        if r["measure_id"] in ("HAC_PAYMENT_REDUCTION", "VBP_TPS") or r["measure_id"].endswith("_HRRP"):
            ms[r["facility_id"]][r["measure_id"]] = r
    per = {}
    for h in summary:
        fid = h["facility_id"]
        base = (inp.get(fid) or {}).get("medicare_payment")
        base = base if base and base > 0 else None
        m = ms.get(fid, {})
        hac = (m.get("HAC_PAYMENT_REDUCTION") or {}).get("value_text")
        hrrp = [r for k, r in m.items() if k.endswith("_HRRP") and r.get("value_num") is not None]
        over = [r for r in hrrp if r["value_num"] > 1]
        per[fid] = {"base": base, "hac": hac, "hac_penalty": round(base * 0.01) if base and hac == "Yes" else None,
                    "hrrp_over": [(r["plain_name"].split(": ")[-1].replace(" (penalty program)", ""), r["value_num"]) for r in over],
                    "hrrp_count": len(hrrp), "vbp": (m.get("VBP_TPS") or {}).get("value_num"),
                    "at_stake": round(base * 0.06) if base else None,
                    "hrrp_cap": round(base * 0.03) if base else None, "vbp_withhold": round(base * 0.02) if base else None}
    return per


def build_extra(store, summary, inpatient, hm_rows, counties_geo, zips):
    ownership, systems, sales = build_ownership(store, summary)
    zc = zip_to_county(counties_geo, zips)
    market, county_market = build_market(store, summary, zc)
    apc_summary, hosp_apc = build_outpatient(store, summary)
    pos = {r["facility_id"]: r for r in store.read("core.hospital_pos")}
    hpt, hpt_all = build_hpt(store, summary)
    penalties = build_penalties(summary, inpatient, hm_rows)
    store.write("mart.health_system", [{k: v for k, v in s.items() if k not in ("aka",)} | {"facility_ids": ",".join(s["facility_ids"])}
                                       for s in systems])
    store.write("mart.hospital_apc", hosp_apc)
    store.write("mart.apc_summary", apc_summary)
    store.write("mart.penalty_estimate", [{"facility_id": f, **{k: v for k, v in p.items() if k != "hrrp_over"},
                                           "hrrp_over_count": len(p["hrrp_over"])} for f, p in penalties.items()])
    return {"ownership": ownership, "systems": systems, "sales": sales, "market": market, "county_market": county_market,
            "apc_summary": apc_summary, "hospital_apc": hosp_apc, "pos": pos, "hpt": hpt, "hpt_all": hpt_all,
            "penalties": penalties}


# ---------------------------------------------------------------- executive analytics
def _index(rows, vol, pay, med):
    if len([r for r in rows if r.get(pay) and r.get(med)]) < 3:
        return None  # too few services to compare fairly
    num = sum((r.get(vol) or 0) * (r.get(pay) or 0) for r in rows if r.get(pay) and r.get(med))
    den = sum((r.get(vol) or 0) * (r.get(med) or 0) for r in rows if r.get(pay) and r.get(med))
    return round(num / den, 3) if den else None


def build_analytics(summary, hosp_drg, hosp_apc, county_market, hm_rows):
    """Medicare price indexes (volume-weighted payment against the Texas median for the same services),
    charge-to-payment ratios, county market concentration and each hospital's local competitors."""
    drg, apc = defaultdict(list), defaultdict(list)
    for r in hosp_drg:
        drg[r["facility_id"]].append(r)
    for r in hosp_apc:
        apc[r["facility_id"]].append(r)
    pi = {r["facility_id"]: r["value_text"] for r in hm_rows if r["measure_id"] == "PI_MEETS"}
    county = {}
    for c, m in county_market.items():
        shares = [h["share"] for h in m["hospitals"]]
        county[c] = {"hhi": round(sum(s * s for s in shares)), "top_share": shares[0] if shares else None,
                     "cases": m["cases"], "stay_pct": m["stay_pct"]}
    per = {}
    for h in summary:
        fid = h["facility_id"]
        d, a = drg.get(fid, []), apc.get(fid, [])
        charges = sum((r.get("discharges") or 0) * (r.get("avg_charges") or 0) for r in d)
        pays = sum((r.get("discharges") or 0) * (r.get("avg_medicare_payment") or 0) for r in d)
        cm = county_market.get((h.get("county") or "").upper()) or {}
        comp = [x for x in cm.get("hospitals", []) if x["h"]["facility_id"] != fid][:5]
        mine = next((x["share"] for x in cm.get("hospitals", []) if x["h"]["facility_id"] == fid), None)
        per[fid] = {"ip_index": _index(d, "discharges", "avg_medicare_payment", "tx_median_medicare_payment"),
                    "op_index": _index(a, "services", "avg_medicare_payment", "tx_median_medicare_payment"),
                    "markup": round(charges / pays, 2) if pays else None, "pi": pi.get(fid),
                    "home_share": mine, "competitors": comp,
                    "county_hhi": (county.get((h.get("county") or "").upper()) or {}).get("hhi")}
    return per, county
