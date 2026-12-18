"""Static site generator. Renders every page from the reporting tables (rb_mart)."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup

from rb.common.config import Settings, load_dataset_config
from rb.marts.build import DOMAINS, FIN_METRICS, HEADLINE
from rb.site import charts
from rb.site.pages import PAGES
from rb.site.keywords import drg_keywords
from rb.common.parse import slugify

HERE = Path(__file__).resolve().parent
FIXED_PAGES = ["/", "/hospitals/", "/rural/", "/measures/", "/compare/", "/counties/", "/cities/", "/finance/", "/drg/",
               "/systems/", "/outpatient/", "/price-transparency/", "/executive/", "/downloads/hospital/", "/data-periods/", "/rural-access/"] + \
    [f"/{k}/" for k in PAGES]


@dataclass
class Site:
    files: dict[str, bytes] = field(default_factory=dict)  # path -> content
    page_count: int = 0
    hospital_pages: int = 0


def _d_short(v):
    if not v:
        return "?"
    try:
        return datetime.fromisoformat(str(v)[:10]).strftime("%b %Y")
    except ValueError:
        return str(v)


def _stamp(last_load: dict) -> dict:
    loaded = last_load.get("data_loaded_at")
    try:
        dt = datetime.fromisoformat(str(loaded).replace("Z", "+00:00")).astimezone(ZoneInfo("America/Chicago"))
        loaded_s = dt.strftime("%-d %b %Y")
    except Exception:
        loaded_s = str(loaded)[:10]
    rel = last_load.get("source_release_date")
    try:
        rel_s = datetime.fromisoformat(str(rel)[:10]).strftime("%-d %b %Y")
    except Exception:
        rel_s = str(rel or "unknown")
    return {"loaded": loaded_s, "release": rel_s, "loaded_iso": str(loaded)[:10]}


def _feed(fid, h, marts, sinfo) -> bytes:
    """Atom feed: one entry per CMS release in which this hospital's published results changed."""
    from xml.sax.saxutils import escape as x
    d = marts["quality_api"][fid]
    rels, meta = d["releases"], marts.get("history_meta", {})
    by_rel = defaultdict(list)
    for m, es_ in d["values"].items():
        for i, e in enumerate(es_):
            if i == 0:
                continue
            f = lambda e: e[1] if e[1] is not None else ("" if e[2] is None else f"{e[2]:g}")
            if f(es_[i - 1]) != f(e):
                by_rel[e[0]].append(f"{(meta.get(m) or {}).get('plain_name') or m}: {f(es_[i - 1])} to {f(e)}")
    url = sinfo["url"] + h["url_path"]
    entries = []
    for ri in sorted(by_rel, reverse=True)[:8]:
        rel = rels[ri]
        body = "\n".join(sorted(by_rel[ri])[:40])
        entries.append(f"<entry><id>{x(url)}#release-{rel}</id><title>{x(h['name'].title())}: CMS results changed in the {_d_short(rel)} release</title>"
                       f"<updated>{rel}T00:00:00Z</updated><link href=\"{x(url)}#trends\"/><content type=\"text\">{x(body)}</content></entry>")
    upd = rels[-1] if rels else "2000-01-01"
    return (f'<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom"><id>{x(url)}</id>'
            f"<title>{x(h['name'].title())}: new CMS results ({x(sinfo['name'])})</title><updated>{upd}T00:00:00Z</updated>"
            f'<link href="{x(url)}"/><author><name>{x(sinfo["name"])}</name></author>' + "".join(entries) + "</feed>").encode()


def _pfmt(v, unit=""):
    if v is None:
        return "Not available"
    if unit == "money":
        return charts.money(v)
    if unit == "days1":
        return f"{v:.1f}"
    if unit == "stars":
        return charts.fmt(v, "stars") if float(v).is_integer() else f"{v:.1f} stars"
    if unit == "percent":
        return f"{v:.1f}%"
    return charts.fmt(v, unit)


def _peer_ctx(fid, h, fin, marts, hs_by_id, fin_by, clin_by):
    from rb.marts.features import PEER_METRICS, peer_values, _med, _q
    peers = [p["facility_id"] for p in (marts.get("peers") or {}).get(fid, []) if p["facility_id"] in hs_by_id]
    me = peer_values(h, fin)
    pv = [peer_values(hs_by_id[p], fin_by.get(p)) for p in peers]
    table = []
    for col, label, unit, hib in PEER_METRICS:
        xs = [v[col] for v in pv]
        med = _med(xs)
        best = (_q(xs, 0.75) if hib else _q(xs, 0.25)) if hib is not None else None
        x = me[col]
        verdict, cls = "", ""
        if x is not None and med is not None and hib is not None:
            gap = x - med
            tol = 1.0 if unit == "percent" else (abs(med) * 0.05 or 0.01)
            verdict, cls = ("Similar", "") if abs(gap) <= tol else (("Better", "better") if (gap > 0) == hib else ("Worse", "worse"))
        if x is None and med is None:
            continue
        table.append({"label": label, "unit": unit, "v": x, "med": med, "best": best, "verdict": verdict, "cls": cls})
    opp = (marts.get("opportunity") or {}).get(fid, [])
    f = {"los": 0.30, "share": 0.25}
    total = sum((r["gross_median"] or 0) * f.get(r["key"], 1) for r in opp)
    clin = clin_by.get(fid) or {}
    return {"peer_list": [{"h": hs_by_id[p]} for p in peers], "peer_table": table, "opp": opp, "opp_total": total,
            "lines": (marts.get("service_lines") or {}).get(fid, []),
            "clin": sorted(clin.items(), key=lambda kv: -kv[1]), "clin_total": sum(clin.values()),
            "post": (marts.get("post_acute") or {}).get(fid),
            "alerts_on": os.environ.get("RB_ALERTS_ENABLED") == "1"}


def _default_release(releases: list[str]) -> int | None:
    """Index of the earlier release closest to one year before the current one."""
    if len(releases) < 2:
        return None
    cur = datetime.fromisoformat(releases[-1])
    return min(range(len(releases) - 1), key=lambda i: abs((cur - datetime.fromisoformat(releases[i])).days - 365))


def _trend_ctx(fid, rows, h, marts, releases, default_rel) -> dict:
    """Trend charts, release comparison rows and yearly tables for one hospital page."""
    spark = []
    for s in (marts.get("quality_spark") or {}).get(fid, []):
        chart = []
        for p in s["points"]:
            when = f"{_d_short(p['ps'])} to {_d_short(p['pe'])}" if p.get("pe") else f"{_d_short(p['release'])} release"
            tip = f"{when}: {charts.fmt(p['v'], s['unit'])}"
            if p.get("tx") is not None:
                tip += f" · Texas average {charts.fmt(p['tx'], '' if s['unit'] == 'stars' else s['unit'])}"
            chart.append({"x": p["pe"] or p["release"], "v": p["v"], "tx": p.get("tx"), "tip": tip})
        spark.append(dict(s, chart=chart))
    api = (marts.get("quality_api") or {}).get(fid, {}).get("values", {})
    hist_rows = [r for r in rows if r["measure_id"] in api]
    if "STAR_OVERALL" in api:
        hist_rows.insert(0, {"measure_id": "STAR_OVERALL", "plain_name": "Overall star rating", "unit": "stars",
                             "higher_is_better": True, "value_num": h.get("overall_rating_num"),
                             "value_text": h.get("overall_rating"), "period_start": None, "period_end": None})
    fy = sorted((marts.get("finance_trend") or {}).get(fid, []), key=lambda r: r["fy_end"])
    fin_years = []
    for prev, cur in zip([None] + fy, fy):
        a, b = cur.get("net_patient_revenue"), prev and prev.get("net_patient_revenue")
        fin_years.append(dict(cur, npr_chg=round((a - b) / abs(b) * 100, 1) if a is not None and b else None))
    return {"spark": spark, "hist_rows": hist_rows, "releases": releases, "default_rel": default_rel,
            "util": (marts.get("util_years") or {}).get(fid, []), "fin_years": fin_years}


def _fin_tx(trend_by: dict) -> list[dict]:
    by = defaultdict(list)
    for rows in trend_by.values():
        for r in rows:
            if r.get("operating_margin") is not None and r.get("fy_end"):
                by[r["fy_end"][:4]].append(r["operating_margin"])
    out = []
    for y in sorted(by):
        ms = sorted(by[y])
        if len(ms) >= 20:
            out.append({"year": y, "n": len(ms), "margin": ms[len(ms) // 2] if len(ms) % 2 else (ms[len(ms) // 2 - 1] + ms[len(ms) // 2]) / 2,
                        "neg": 100 * sum(1 for m in ms if m < 0) / len(ms)})
    return out


def _tx_quality_charts(series):
    out = []
    for s in series:
        chart = [{"x": p["release"], "v": p["median"], "tx": None,
                  "tip": f"{_d_short(p['release'])} release: {charts.fmt(p['median'], '' if s['unit'] == 'stars' else s['unit'])}"
                         + (f" · {p['share_4_5']:.0f}% with 4 or 5 stars" if p.get("share_4_5") is not None else "")}
                 for p in s["points"]]
        out.append(dict(s, chart=chart, first=s["points"][0], last=s["points"][-1]))
    return out


def env() -> Environment:
    e = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html"]),
                    undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    e.filters["fmt"] = charts.fmt
    e.filters["d_short"] = _d_short
    e.filters["money"] = charts.money
    e.filters["pfmt"] = _pfmt
    e.filters["pct_chg"] = lambda v: "" if v is None else (f"+{v:.1f}%" if v > 0 else (f"−{abs(v):.1f}%" if v < 0 else "0.0%"))
    e.globals.update(linechart=charts.line, scatter=charts.scatter, bar=charts.compare_bar, dist=charts.distribution, stars=charts.stars, trendchart=charts.trend)
    return e


def render_site(marts: dict, settings: Settings) -> Site:
    E = env()
    site = Site()
    summary = marts["hospital_summary"]
    hm = marts["hospital_measure"]
    ss = marts["state_summary"]
    stamp = _stamp(marts["last_load"])
    # Static files are cached for a year, so the version must change whenever their content does.
    import hashlib
    asset_v = hashlib.sha256(b"".join(f.read_bytes() for f in sorted((HERE / "static").iterdir()))).hexdigest()[:10]
    sinfo = {"name": settings.site_name, "url": settings.site_url.rstrip("/"), "state": settings.state,
             "state_name": settings.state_name}
    span = marts.get("history_span") or {"quality_releases": None, "years": [], "finance_years": []}
    common = {"site": sinfo, "stamp": stamp, "asset_v": asset_v, "noindex": False,
              "periods": marts.get("data_periods", []), "span": span}
    pages: list[str] = []

    def put(path: str, tpl: str, title: str, description: str, **ctx):
        html = E.get_template(tpl).render(**common, path=path, title=title, description=description, **ctx)
        site.files[path + ("index.html" if path.endswith("/") else "")] = html.encode()
        pages.append(path)

    by_fac = defaultdict(list)
    for r in hm:
        by_fac[r["facility_id"]].append(r)
    hs_by_id = {h["facility_id"]: h for h in summary}
    sources = [c.dataset_id for c in load_dataset_config() if c.enabled and c.level == "hospital" and c.source == "pdc"]

    fin_by = {f["facility_id"]: f for f in marts.get("finance", [])}
    fin_medians = marts.get("fin_medians", {"Texas": {}})
    inp_by = {r["facility_id"]: r for r in marts.get("inpatient", [])}
    drg_by = defaultdict(list)
    for r in marts.get("hospital_drg", []):
        drg_by[r["facility_id"]].append(r)
    inp_year = marts.get("inp_year", "the latest year")
    apc_by = defaultdict(list)
    for r in marts.get("hospital_apc", []):
        apc_by[r["facility_id"]].append(r)
    own_by, mkt_by, pos_by = marts.get("ownership", {}), marts.get("market", {}), marts.get("pos", {})
    pen_by, hpt_by, cmkt = marts.get("penalties", {}), marts.get("hpt", {}), marts.get("county_market", {})
    extra_ctx = {"svc_year": marts.get("svc_year"), "op_year": marts.get("op_year"),
                 "county_pages": {h["county_slug"] for h in summary if h.get("county")}}
    from rb.site import report as rep
    peer_med, tx_med = rep.medians(summary, fin_by)
    empty_own = {"enrollment": None, "owners": [], "system": None, "systems": [], "sales": []}
    empty_pen = {"base": None, "hac": None, "hac_penalty": None, "hrrp_over": [], "hrrp_count": 0, "vbp": None,
                 "at_stake": None, "hrrp_cap": None, "vbp_withhold": None}

    clin_by = marts.get("clinicians", {})
    releases = marts.get("releases", [])
    default_rel = _default_release(releases)
    hdy = marts.get("hosp_drg_years", {})
    inp_prev = str(int(inp_year) - 1) if str(inp_year).isdigit() else None

    # ---- hospital pages + JSON
    for h in summary:
        fin = fin_by.get(h["facility_id"])
        fid = h["facility_id"]
        apcs = sorted(apc_by.get(fid, []), key=lambda r: -(r["services"] or 0))[:12]
        xh = dict(own=own_by.get(fid, empty_own), pos=pos_by.get(fid), mkt=mkt_by.get(fid), apcs=apcs,
                  pen=pen_by.get(fid, empty_pen), hpt=hpt_by.get(fid, []), **extra_ctx)
        drgs = sorted(drg_by.get(h["facility_id"], []), key=lambda r: -(r["discharges"] or 0))[:12]
        drgs = [dict(d, prev_pay=hdy.get((fid, d["drg_code"]), {}).get(inp_prev)) for d in drgs]
        for d in drgs:
            d["pay_chg"] = round((d["avg_medicare_payment"] - d["prev_pay"]) / d["prev_pay"] * 100, 1) \
                if d["prev_pay"] and d["avg_medicare_payment"] is not None else None
        rows = [r for r in by_fac[h["facility_id"]] if r["show_on_page"]]
        rows.sort(key=lambda r: r["display_order"])
        sections = [(k, label, [r for r in rows if r["domain"] == k]) for k, label in DOMAINS]
        tiles = []
        for col, m in HEADLINE.items():
            r = next((x for x in rows if x["measure_id"] == m), None)
            if r:
                tiles.append(r)
        jsonld = {"@context": "https://schema.org", "@type": "Hospital", "name": h["name"].title(),
                  "url": sinfo["url"] + h["url_path"], "telephone": h.get("phone"),
                  "address": {"@type": "PostalAddress", "streetAddress": (h.get("address") or "").title(),
                              "addressLocality": (h.get("city") or "").title(), "addressRegion": settings.state,
                              "postalCode": h.get("zip"), "addressCountry": "US"}}
        fn_overall = None
        if h.get("overall_rating_footnote"):
            from rb.common.parse import footnote_codes
            fn_overall = " ".join(marts.get("footnotes", {}).get(c, "") for c in
                                  footnote_codes(h["overall_rating_footnote"])) or None
        desc = (f"Medicare quality, patient experience and cost measures for {h['name'].title()} in "
                f"{(h['city'] or '').title()}, {settings.state_name}, compared with {settings.state_name} and national figures.")
        tr_ctx = _trend_ctx(fid, rows, h, marts, releases, default_rel)
        tr_ctx.update(_peer_ctx(fid, h, fin, marts, hs_by_id, fin_by, clin_by))
        put(h["url_path"], "hospital.html", f"{h['name'].title()}, {(h['city'] or '').title()} | {settings.site_name}",
            desc, h=h, sections=sections, tiles=tiles, sources=sources, fn_overall=fn_overall,
            fin=fin, peer=fin_medians.get(fin["bed_band"], {}) if fin else {}, texas_fin=fin_medians["Texas"],
            fin_metrics=FIN_METRICS, inp=inp_by.get(h["facility_id"]), inp_median=marts.get("inp_median"),
            drgs=drgs, inp_year=inp_year, nearest=hs_by_id.get(h.get("nearest_er_id")),
            trend=[(r["fy_end"][:4], r["operating_margin"]) for r in sorted(
                marts.get("finance_trend", {}).get(h["facility_id"], []), key=lambda r: r["fy_end"])],
            jsonld=Markup(json.dumps(jsonld).replace("</", "<\\/")), **xh, **tr_ctx)
        if fid in marts.get("quality_api", {}):
            site.files[f"/api/v1/history/{fid}.json"] = json.dumps(marts["quality_api"][fid], separators=(",", ":")).encode()
        cardrows, notes = rep.card(h, fin, peer_med.get(h.get("peer_group"), {}), tx_med)
        pen = xh["pen"]
        if pen.get("hac_penalty"):
            notes.insert(0, ("worse", f"Medicare cuts this hospital's inpatient payments by 1% under the hospital-acquired condition program, about {charts.money(pen['hac_penalty'])} a year."))
        if pen.get("hrrp_over"):
            notes.insert(0, ("worse", f"Readmissions are above expected for {len(pen['hrrp_over'])} of {pen['hrrp_count']} conditions in Medicare's readmissions penalty program."))
        put(h["url_path"] + "report/", "report.html", f"{h['name'].title()} benchmark report | {settings.site_name}",
            f"Benchmark report for {h['name'].title()}: quality, finances, Medicare payment programs and market against peer hospitals.",
            h=h, card=cardrows, notes=notes, **{k: tr_ctx[k] for k in ("peer_list", "peer_table", "opp", "opp_total")}, peer_n=peer_med.get(h.get("peer_group"), {}).get("_n", 0),
            drgs=drgs, home_mkt=cmkt.get((h.get("county") or "").upper()),
            ana=marts.get("analytics", {}).get(fid) or {"ip_index": None, "op_index": None, "markup": None, "home_share": None,
                                                     "county_hhi": None, "pi": None, "competitors": []}, **xh)
        if fid in marts.get("quality_api", {}):
            site.files[f"/feeds/hospital/{fid}.xml"] = _feed(fid, h, marts, sinfo)
        from rb.site.deck import build_deck
        site.files[f"/downloads/hospital/{fid}-briefing.pptx"] = build_deck(
            h, fin, {**tr_ctx, "pen": xh["pen"], "mkt": xh["mkt"], "ana": marts.get("analytics", {}).get(fid) or {}},
            stamp, settings.site_name, sinfo["url"], settings.state_name)
        site.files[f"/data/hospital/{h['facility_id']}.json"] = json.dumps({
            "id": h["facility_id"], "name": h["name"].title(), "url": h["url_path"],
            "overall_rating": h["overall_rating_num"],
            "facts": {"city": (h["city"] or "").title(), "county": (h["county"] or "").title(), "type": h["hospital_type"],
                      "er": h["emergency_services"], "beds": h.get("beds"), "rural": h.get("rural_urban"),
                      "nearest_er": h.get("nearest_er_miles"), "margin": (fin or {}).get("operating_margin"),
                      "pay": (inp_by.get(h["facility_id"]) or {}).get("medicare_payment_per_discharge"),
                      "recommend": h.get("recommend_pct"),
                      "system": ((own_by.get(h["facility_id"]) or {}).get("system") or {}).get("name")},
            "measures": [{"id": r["measure_id"], "name": r["plain_name"], "unit": r["unit"], "v": r["value_num"],
                          "tx": r["tx_value"], "nat": r["national_value"], "order": r["display_order"],
                          "d": r["domain"], "hib": r["higher_is_better"]}
                         for r in rows]}, separators=(",", ":")).encode()
    site.hospital_pages = len(summary)
    site.files["/data/releases.json"] = json.dumps(marts.get("releases", [])).encode()
    site.files["/data/hospitals.json"] = json.dumps(
        [{"id": h["facility_id"], "name": h["name"].title(), "city": (h["city"] or "").title(),
          "county": (h["county"] or "").title(), "stars": h["overall_rating_num"], "er": h["emergency_services"] == "Yes",
          "rural": h.get("rural_urban") == "Rural" or bool(h["critical_access"]) or bool(h["rural_emergency"]),
          "cah": bool(h["critical_access"]), "type": h["hospital_type"]} for h in summary],
        separators=(",", ":")).encode()

    # ---- removed hospitals (WEB-12)
    for r in marts.get("removed", []):
        put(f"/hospital/{r['facility_id']}-{r['slug']}/", "removed.html", f"{r['name'].title()} | {settings.site_name}",
            "This hospital is no longer listed in Medicare's hospital data.", r=r)

    # ---- dashboard
    tlabel = {"Acute Care Hospitals": "Acute care", "Critical Access Hospitals": "Critical access",
              "Psychiatric": "Psychiatric", "Childrens": "Children's", "Rural Emergency Hospital": "Rural emergency",
              "Acute Care - Veterans Administration": "VA acute care", "Acute Care - Department of Defense": "DoD acute care"}
    rating_items = [(f"{k} star{'s' if k != '1' else ''}" if k != "Not Available" else "Not rated", n)
                    for k, n in ss["rating_distribution"].items()]
    type_items = [(tlabel.get(k, k)[:26], n) for k, n in ss["by_type"].items()]
    own_items = [(k.replace("Voluntary non-profit - ", "Non-profit, ").replace("Government - ", "Government, ")[:26], n)
                 for k, n in ss["by_ownership"].items()]
    geo = marts["geo_summary"]
    counties = [g for g in geo if g["geo_level"] == "county"]
    cities = [g for g in geo if g["geo_level"] == "city"]
    put("/", "index.html", f"{settings.state_name} hospital quality and cost data | {settings.site_name}",
        f"Medicare quality, patient experience and cost data for all {ss['hospitals']} {settings.state_name} hospitals.",
        ss=ss, rating_items=rating_items, type_items=type_items, own_items=own_items,
        top_counties=sorted(counties, key=lambda g: -g["hospitals"])[:24])

    put("/hospitals/", "hospitals.html", f"All {settings.state_name} hospitals | {settings.site_name}",
        f"Directory of {len(summary)} {settings.state_name} hospitals with star ratings and patient survey results.",
        hs=summary, counties=sorted({h["county"] for h in summary if h["county"]}),
        types=sorted({h["hospital_type"] for h in summary}))

    # ---- county and city pages
    for level, items, idx in (("county", counties, "/counties/"), ("city", cities, "/cities/")):
        for g in items:
            ids = g["facility_ids"].split(",")
            nm = g["name"].title() + (" County" if level == "county" else "")
            put(f"/{level}/{g['slug']}/", "geo.html", f"Hospitals in {nm}, {settings.state_name} | {settings.site_name}",
                f"{g['hospitals']} hospitals in {nm}, {settings.state_name}, with Medicare star ratings and survey results.",
                g=g, hs=[hs_by_id[i] for i in ids if i in hs_by_id], ctx_year=marts.get("ctx_year"),
                cm=cmkt.get(g["name"].upper()) if level == "county" else None, svc_year=marts.get("svc_year"),
                state_ctx=marts.get("ctx_latest", {}).get(("state", settings.state), {}),
                ctx_trend=[(str(t["year"]), t["pymt"]) for t in sorted(
                    marts.get("ctx_trend", {}).get(("county", g["name"].upper()), []), key=lambda t: t["year"])][-6:]
                if level == "county" else [])
        put(idx, "geo_index.html", f"{settings.state_name} hospitals by {level} | {settings.site_name}",
            f"{settings.state_name} hospitals listed by {level}.", level=level, gs=items)

    # ---- measure pages
    by_measure = defaultdict(list)
    for r in hm:
        if r["show_on_page"] and r["facility_id"] in hs_by_id:
            by_measure[r["measure_id"]].append(r)
    groups = []
    for key, label in DOMAINS:
        ms = []
        for mid_, rows in by_measure.items():
            m = rows[0]
            if m["domain"] != key:
                continue
            ms.append(m)
            pub = sorted([dict(r, h=hs_by_id[r["facility_id"]]) for r in rows if r["value_num"] is not None],
                         key=lambda r: (r["tx_rank"] if r["tx_rank"] is not None else 0, r["h"]["name"]))
            if m["higher_is_better"] is None:
                pub.sort(key=lambda r: -r["value_num"])
            unpub = sorted([dict(r, h=hs_by_id[r["facility_id"]]) for r in rows if r["value_num"] is None],
                           key=lambda r: r["h"]["name"])
            put(f"/measure/{mid_.lower()}/", "measure.html", f"{m['plain_name']} in {settings.state_name} hospitals | {settings.site_name}",
                f"{m['plain_name']}: {settings.state_name} and national values and every {settings.state_name} hospital's published result.",
                m=m, published=pub, unpublished=unpub)
        ms.sort(key=lambda m: m["display_order"])
        groups.append((key, label, ms))
    put("/measures/", "measures.html", f"Measures | {settings.site_name}",
        "Every Medicare hospital measure shown on this site, in plain English.", groups=groups)

    # ---- finance and DRG pages
    fins = sorted([dict(f, h=hs_by_id[f["facility_id"]]) for f in marts.get("finance", [])], key=lambda f: f["h"]["name"])
    groups_order = ["Texas", "1 to 25 beds", "26 to 99 beds", "100 to 299 beds", "300 or more beds"]
    put("/finance/", "finance.html", f"{settings.state_name} hospital finances | {settings.site_name}",
        f"Operating margins, revenue, uncompensated care and cash for {settings.state_name} hospitals from Medicare cost reports.",
        fin=fins, total=len(summary), metrics=FIN_METRICS, medians=fin_medians,
        groups=[g for g in groups_order if g in fin_medians])
    drg_rows = defaultdict(list)
    for r in marts.get("hospital_drg", []):
        drg_rows[r["drg_code"]].append(dict(r, h=hs_by_id[r["facility_id"]]))
    put("/drg/", "drg_index.html", f"Medicare inpatient services in {settings.state_name} | {settings.site_name}",
        f"Medicare hospital stays and payments by diagnosis group at {settings.state_name} hospitals.",
        drgs=[dict(d, keywords=drg_keywords(d["drg_desc"])) for d in marts.get("drg_summary", [])], inp_year=inp_year)
    for d in marts.get("drg_summary", []):
        put(f"/drg/{d['drg_code']}/", "drg.html", f"DRG {d['drg_code']} {d['drg_desc'].capitalize()} in {settings.state_name} | {settings.site_name}",
            f"{d['drg_desc'].capitalize()}: Medicare discharges and payments at {settings.state_name} hospitals.",
            d=d, rows=sorted(drg_rows[d["drg_code"]], key=lambda r: -(r["discharges"] or 0)), inp_year=inp_year,
            d_years=marts.get("drg_years", {}).get(d["drg_code"], []))

    # ---- outpatient (APC) pages
    apc_rows = defaultdict(list)
    for r in marts.get("hospital_apc", []):
        apc_rows[r["apc_code"]].append(dict(r, h=hs_by_id[r["facility_id"]]))
    put("/outpatient/", "outpatient_index.html", f"Medicare outpatient services in {settings.state_name} | {settings.site_name}",
        f"Medicare outpatient services and payments by payment group at {settings.state_name} hospitals.",
        apcs=[dict(d, keywords=drg_keywords(d["apc_desc"])) for d in marts.get("apc_summary", [])], **extra_ctx)
    for d in marts.get("apc_summary", []):
        put(f"/outpatient/{d['apc_code']}/", "outpatient.html", f"{d['apc_desc']} (APC {d['apc_code']}) in {settings.state_name} | {settings.site_name}",
            f"{d['apc_desc']}: Medicare outpatient services and payments at {settings.state_name} hospitals.",
            d=d, rows=sorted(apc_rows[d["apc_code"]], key=lambda r: -(r["services"] or 0)), **extra_ctx)

    # ---- systems and owners
    systems = marts.get("systems", [])
    put("/systems/", "systems.html", f"Hospital systems and owners in {settings.state_name} | {settings.site_name}",
        f"Health systems and owners of {settings.state_name} hospitals, and hospital sales and mergers, from Medicare ownership records.",
        systems=systems, sales=marts.get("sales", []), total=len(summary),
        covered=len({f for s_ in systems for f in s_["facility_ids"]}))
    rated_all = [h["overall_rating_num"] for h in summary if h["overall_rating_num"] is not None]
    for s_ in systems:
        put(f"/system/{s_['slug']}/", "system.html", f"{s_['name'].title()}: {settings.state_name} hospitals | {settings.site_name}",
            f"{s_['hospitals']} {settings.state_name} hospitals owned or operated by {s_['name'].title()}, with quality and finances.",
            s=s_, hs=sorted([hs_by_id[f] for f in s_["facility_ids"]], key=lambda h: h["name"]),
            state_stars=sum(rated_all) / len(rated_all) if rated_all else 0, texas_margin=fin_medians["Texas"].get("operating_margin"))

    # ---- price transparency enforcement
    from collections import Counter as _Counter
    acts = marts.get("hpt_all", [])
    put("/price-transparency/", "price_transparency.html", f"Hospital price transparency enforcement in {settings.state_name} | {settings.site_name}",
        f"CMS price transparency warning notices, corrective action plans and penalties for {settings.state_name} hospitals.",
        acts=acts, matched=sum(1 for a in acts if a["h"]), by_action=_Counter(a["action"] for a in acts).most_common(6))

    # ---- map
    mp = marts.get("map")
    if mp:
        def bins(vals, key):
            xs = sorted(v for v in vals if v is not None)
            if not xs:
                return lambda v: 0
            qs = [xs[int(len(xs) * q)] for q in (0.25, 0.5, 0.75)]
            return lambda v: 0 if v is None else 1 + sum(v > q for q in qs)
        bh = lambda v: min(v, 4) if v else 0
        bd = bins([c["nearest_er_miles"] for c in mp["counties"]], "d")
        bp = bins([c["pymt"] for c in mp["counties"]], "p")
        cs = [dict(c, bin_h=bh(c["hospitals"]), bin_d=bd(c["nearest_er_miles"]), bin_p=bp(c["pymt"]))
              for c in mp["counties"]]
        far = sorted([c for c in cs if c["nearest_er_miles"] is not None], key=lambda c: -c["nearest_er_miles"])[:15]
        legend = [("Lowest", "#c9daf0"), ("", "#8fb4e3"), ("", "#4f86c9"), ("Highest", "#1f5aa0"), ("No data or none", "#eef1f5"),
                  ("Critical access hospital", "#b3470b"), ("Rural emergency hospital", "#6a3d9a"), ("Other hospital", "#1b2430")]
        put("/map/", "map.html", f"Map of {settings.state_name} hospitals | {settings.site_name}",
            f"Map of {settings.state_name} hospitals and counties, with distance to the nearest emergency department.",
            m=dict(mp, counties=cs), hs=summary, far=far, legend=[(l or "·", c) for l, c in legend])

    # ---- downloads, API, change feed
    import csv as _csv
    import io as _io

    def to_csv(rows, cols):
        buf = _io.StringIO()
        w = _csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in cols})
        return buf.getvalue().encode()

    hcols = ["facility_id", "name", "address", "city", "county", "zip", "phone", "hospital_type", "ownership",
             "emergency_services", "overall_rating", "patient_star", "recommend_pct", "readmission_rate", "death_rate",
             "mspb_ratio", "beds", "peer_group", "rural_urban", "operating_margin", "uncompensated_care_pct",
             "net_patient_revenue", "medicare_discharges", "medicare_payment_per_discharge", "nearest_er_miles", "system", "service_count", "operating_rooms", "staff_rn",
             "hac_penalty_estimate", "medicare_service_area_cases", "lat", "lon", "url_path"]
    mcols = ["facility_id", "measure_id", "plain_name", "official_name", "domain", "unit", "value_text", "value_num",
             "compared_to_national", "lower_estimate", "higher_estimate", "tx_value", "tx_value_basis", "national_value",
             "footnote", "footnote_text", "period_start", "period_end"]
    fcols = ["facility_id", "report_name", "fiscal_year_begin", "fiscal_year_end", "beds", "peer_group", "net_patient_revenue",
             "operating_expense", "net_income_patients", "other_income", "net_income", "operating_margin", "total_margin",
             "uncompensated_care_cost", "uncompensated_care_pct", "charity_care_cost", "bad_debt_expense", "total_costs",
             "current_ratio", "occupancy_pct", "medicare_day_share", "medicaid_day_share", "fte_employees", "flags"]
    dcols = ["facility_id", "drg_code", "drg_desc", "discharges", "avg_charges", "avg_total_payment", "avg_medicare_payment",
             "tx_median_medicare_payment"]
    ocols = ["facility_id", "apc_code", "apc_desc", "beneficiaries", "services", "avg_charges", "avg_allowed",
             "avg_medicare_payment", "tx_median_medicare_payment"]
    scols = ["name", "hospitals", "rural", "beds", "avg_stars", "median_margin", "net_patient_revenue", "facility_ids"]
    chcols = ["effective_date", "chow_type", "seller_ccn", "seller_name", "seller_dba", "buyer_ccn", "buyer_name", "buyer_dba"]
    pcols = ["facility_id", "base", "hac", "hac_penalty", "hrrp_count", "hrrp_over_count", "vbp", "hrrp_cap", "vbp_withhold"]
    for h in summary:
        o = own_by.get(h["facility_id"]) or {}
        h["system"] = (o.get("system") or {}).get("name")
        p_ = pos_by.get(h["facility_id"]) or {}
        h["service_count"], h["operating_rooms"], h["staff_rn"] = p_.get("service_count"), p_.get("operating_rooms"), p_.get("staff_rn")
        h["hac_penalty_estimate"] = (pen_by.get(h["facility_id"]) or {}).get("hac_penalty")
        h["medicare_service_area_cases"] = (mkt_by.get(h["facility_id"]) or {}).get("cases")
    ccols = ["geo_level", "geo_code", "name", "year", "benes_total", "ma_rate", "avg_age", "dual_pct", "pymt_per_capita_std",
             "ip_stays_per_1000", "er_visits_per_1000", "readmission_pct"]
    files = [("hospitals.csv", "one row per hospital with headline figures", summary, hcols),
             ("measures.csv", "every published measure for every hospital", hm, mcols),
             ("finances.csv", "cost report figures and ratios", marts.get("finance", []), fcols),
             ("inpatient_drg.csv", "Medicare discharges and payments by hospital and diagnosis group", marts.get("hospital_drg", []), dcols),
             ("county_medicare.csv", "Medicare population and spending by county and year", marts.get("county_context", []), ccols),
             ("outpatient.csv", "Medicare outpatient services and payments by hospital and payment group (APC)", marts.get("hospital_apc", []), ocols),
             ("systems.csv", "health systems and owners with two or more hospitals", [dict(x, facility_ids=" ".join(x["facility_ids"])) for x in systems], scols),
             ("ownership_changes.csv", "hospital sales and mergers reported to Medicare", marts.get("sales", []), chcols),
             ("payment_programs.csv", "Medicare readmission, hospital-acquired condition and value-based purchasing exposure, estimated", [{"facility_id": f, **p_, "hrrp_over_count": len(p_["hrrp_over"])} for f, p_ in pen_by.items()], pcols),
             ("medicare_by_year.csv", "Medicare inpatient and outpatient volumes and payments by hospital and calendar year",
              [{"facility_id": f, **r} for f, rs in (marts.get("util_years") or {}).items() for r in rs],
              ["facility_id", "year", "discharges", "medicare_payment", "pay_per_discharge", "op_services", "op_payment"]),
             ("drg_by_year.csv", "Texas median Medicare payment by diagnosis group and year",
              [{"drg_code": c, **r} for c, rs in (marts.get("drg_years") or {}).items() for r in rs],
              ["drg_code", "year", "hospitals", "discharges", "median_payment", "chg"]),
             ("data_periods.csv", "the period each source covers and its CMS release date", marts.get("data_periods", []),
              ["source", "start", "end", "released", "cadence"])]
    for name, _, rows, cols in files:
        site.files[f"/downloads/{name}"] = to_csv(rows, cols)
    put("/downloads/", "downloads.html", f"Download the data | {settings.site_name}",
        f"Free CSV downloads and a JSON API for {settings.state_name} hospital data.",
        files=[(f, d) for f, d, _, _ in files], example=summary[0]["facility_id"] if summary else "")
    api_h = [{k: h.get(k) for k in hcols + ["url_path"]} for h in summary]
    site.files["/api/v1/hospitals.json"] = json.dumps(api_h, separators=(",", ":"), default=str).encode()
    for h in summary:
        fid = h["facility_id"]
        site.files[f"/api/v1/hospitals/{fid}.json"] = json.dumps({
            "hospital": {k: h.get(k) for k in hcols + ["url_path"]},
            "measures": [{k: r.get(k) for k in mcols if k != "facility_id"} for r in by_fac[fid]],
            "finance": {k: (fin_by.get(fid) or {}).get(k) for k in fcols if k != "facility_id"} if fin_by.get(fid) else None,
            "inpatient": inp_by.get(fid),
            "drg": [{k: r.get(k) for k in dcols if k != "facility_id"} for r in drg_by.get(fid, [])],
            "data_loaded": marts["last_load"].get("data_loaded_at"),
        }, separators=(",", ":"), default=str).encode()
    measures_api = {}
    for r in hm:
        if r["measure_id"] not in measures_api:
            measures_api[r["measure_id"]] = {k: r.get(k) for k in ("measure_id", "plain_name", "official_name", "domain", "unit",
                                                                   "higher_is_better", "tx_value", "tx_value_basis", "national_value",
                                                                   "period_start", "period_end", "show_on_page")}
    site.files["/api/v1/measures.json"] = json.dumps(list(measures_api.values()), separators=(",", ":"), default=str).encode()
    site.files["/api/v1/outpatient.json"] = json.dumps(marts.get("apc_summary", []), separators=(",", ":"), default=str).encode()
    site.files["/api/v1/systems.json"] = json.dumps([{k: x[k] for k in scols} for x in systems], separators=(",", ":"), default=str).encode()
    site.files["/api/v1/drg.json"] = json.dumps(marts.get("drg_summary", []), separators=(",", ":"), default=str).encode()
    site.files["/api/v1/index.json"] = json.dumps({
        "name": f"{settings.site_name} API", "version": 1, "data_loaded": marts["last_load"].get("data_loaded_at"),
        "cms_release": marts["last_load"].get("source_release_date"), "state": settings.state,
        "endpoints": ["/api/v1/hospitals.json", "/api/v1/hospitals/{facility_id}.json", "/api/v1/measures.json",
                      "/api/v1/drg.json", "/api/v1/outpatient.json", "/api/v1/systems.json"],
        "csv": [f"/downloads/{f}" for f, *_ in files], "licence": "Source data: CMS, public domain."}, indent=1).encode()

    # ---- per-hospital data downloads (ZIP of CSVs)
    import zipfile as _zip
    ana = marts.get("analytics", {})
    contents = [("hospital.csv", "name, address, type, ownership, ratings, peer group, price index and market share"),
                ("measures.csv", "every published quality measure with Texas and national values"),
                ("finances.csv", "latest cost report figures and ratios"),
                ("finance_trend.csv", "operating margin and revenue by fiscal year"),
                ("benchmark.csv", "the scorecard against peer-group and Texas medians"),
                ("inpatient_drg.csv", "Medicare stays and payments by diagnosis group"),
                ("outpatient.csv", "Medicare outpatient services and payments"),
                ("service_area.csv", "Medicare patients by county of residence and market share"),
                ("owners.csv", "organizational owners and operators"),
                ("services_staffing.csv", "services offered, beds, operating rooms and staff"),
                ("payment_programs.csv", "readmissions, hospital-acquired condition and value-based purchasing exposure"),
                ("price_transparency.csv", "CMS price transparency actions"),
                ("quality_history.csv", "quality results as published in each quarterly CMS release since 2021"),
                ("medicare_by_year.csv", "Medicare inpatient and outpatient volumes and payments by calendar year")]
    hist_meta = marts.get("history_meta", {})

    def csv_bom(rows, cols):
        return b"\xef\xbb\xbf" + to_csv(rows, cols)

    for h in summary:
        fid = h["facility_id"]
        fin = fin_by.get(fid) or {}
        cardrows, _ = rep.card(h, fin, peer_med.get(h.get("peer_group"), {}), tx_med)
        o = own_by.get(fid) or empty_own
        p_ = pos_by.get(fid)
        pen = pen_by.get(fid) or empty_pen
        mk = mkt_by.get(fid) or {}
        hrow = {**{k: h.get(k) for k in hcols}, **{k: (ana.get(fid) or {}).get(k) for k in ("ip_index", "op_index", "markup", "pi", "county_hhi")}}
        files_ = {
            "hospital.csv": csv_bom([hrow], list(hrow)),
            "measures.csv": csv_bom(by_fac[fid], mcols),
            "finances.csv": csv_bom([fin] if fin else [], fcols),
            "finance_trend.csv": csv_bom(marts.get("finance_trend", {}).get(fid, []), ["fy_end", "net_patient_revenue", "operating_margin", "beds", "uncompensated_care_cost"]),
            "benchmark.csv": csv_bom([{"group": g, **r} for g, rs in cardrows for r in rs], ["group", "label", "v", "peer", "tx", "verdict"]),
            "inpatient_drg.csv": csv_bom(drg_by.get(fid, []), dcols),
            "outpatient.csv": csv_bom(apc_by.get(fid, []), ocols),
            "service_area.csv": csv_bom(mk.get("counties", []) + [dict(z, county=z["county"], kind="zip") for z in mk.get("zips", [])],
                                        ["county", "zip", "cases", "pct_of_hospital", "share", "pct"]),
            "owners.csv": csv_bom(o.get("owners", []), ["name", "dba", "role", "pct", "since", "types", "city", "state"]),
            "services_staffing.csv": csv_bom([p_] if p_ else [], [k for k in (p_ or {}) if k not in ("row_hash", "last_changed_run_id", "last_changed_at")]),
            "payment_programs.csv": csv_bom([{**pen, "hrrp_over": "; ".join(f"{n} {v:.3f}" for n, v in pen["hrrp_over"])}],
                                            ["base", "hac", "hac_penalty", "hrrp_count", "hrrp_over", "hrrp_cap", "vbp", "vbp_withhold"]),
            "price_transparency.csv": csv_bom(hpt_by.get(fid, []), ["action_date", "action", "hosp_name", "address", "city", "case_id"]),
            "quality_history.csv": csv_bom([
                {"release": releases[e[0]], "measure_id": m, "measure": (hist_meta.get(m) or {}).get("plain_name"),
                 "value": e[1] if e[1] is not None else e[2], "period_start": e[3], "period_end": e[4]}
                for m, es_ in ((marts.get("quality_api") or {}).get(fid, {}).get("values", {})).items() for e in es_],
                ["release", "measure_id", "measure", "value", "period_start", "period_end"]),
            "medicare_by_year.csv": csv_bom((marts.get("util_years") or {}).get(fid, []),
                                            ["year", "discharges", "discharges_chg", "medicare_payment", "pay_per_discharge", "ppd_chg",
                                             "op_services", "op_services_chg", "op_payment"]),
        }
        buf = _io.BytesIO()
        with _zip.ZipFile(buf, "w", _zip.ZIP_DEFLATED) as z:
            for name, data in files_.items():
                zi = _zip.ZipInfo(f"{fid}/{name}", date_time=(2020, 1, 1, 0, 0, 0))
                zi.compress_type = _zip.ZIP_DEFLATED
                z.writestr(zi, data)
            z.writestr(_zip.ZipInfo(f"{fid}/README.txt", date_time=(2020, 1, 1, 0, 0, 0)),
                       (f"{h['name'].title()} (CMS facility ID {fid})\nSource: public CMS data, compiled by {settings.site_name}, "
                        f"data loaded {stamp['loaded']}.\nFiles:\n" + "\n".join(f"  {f}: {d}" for f, d in contents) +
                        f"\nMethodology: {sinfo['url']}/methodology/\n").encode())
        site.files[f"/downloads/hospital/{fid}.zip"] = buf.getvalue()
    put("/downloads/hospital/", "download_hospital.html", f"Download your hospital's data | {settings.site_name}",
        f"Download all public Medicare data for any {settings.state_name} hospital as CSV files.",
        hs=summary, contents=contents)

    # ---- executive analytics
    import statistics as _st
    med = lambda xs: (_st.median([x for x in xs if x is not None]) if any(x is not None for x in xs) else None)
    fins_ = marts.get("finance", [])
    margins = [f["operating_margin"] for f in fins_ if f.get("operating_margin") is not None]
    rec = [h.get("recommend_pct") for h in summary]
    rural = lambda h: "r" if (h.get("rural_urban") == "Rural" or h["critical_access"]) else "u"
    hac_list = sorted([(hs_by_id[f], p_["hac_penalty"]) for f, p_ in pen_by.items() if p_.get("hac_penalty")], key=lambda t: -t[1])
    peers = []
    for g in sorted({h["peer_group"] for h in summary if h.get("peer_group")}):
        hs_ = [h for h in summary if h.get("peer_group") == g]
        ms = [h.get("operating_margin") for h in hs_ if h.get("operating_margin") is not None]
        peers.append({"name": g, "n": len(hs_), "margin": med(ms), "neg": 100 * sum(1 for m in ms if m < 0) / len(ms) if ms else None,
                      "occ": med([(fin_by.get(h["facility_id"]) or {}).get("occupancy_pct") for h in hs_]),
                      "index": med([h.get("ip_price_index") for h in hs_]), "markup": med([h.get("charge_markup") for h in hs_])})
    chhi = marts.get("county_hhi", {})
    hosp_counties = {(h.get("county") or "").upper() for h in summary}
    hhi_top = sorted([(c, v) for c, v in chhi.items() if v["cases"] >= 500 and c != "OUTSIDE TEXAS"], key=lambda kv: -kv[1]["hhi"])[:10]
    # only counties whose own hospitals appear in the service-area file (small hospitals are often fully masked)
    reported = {(hs_by_id[f].get("county") or "").upper() for f in mkt_by}
    leak = sorted([(c, dict(v, slug=slugify(c))) for c, v in chhi.items()
                   if c in reported and v["cases"] >= 200 and v["stay_pct"] is not None],
                  key=lambda kv: kv[1]["stay_pct"])[:10]
    pis = [a.get("pi") for a in ana.values() if a.get("pi")]
    k = {"hospitals": len(summary), "median_margin": med(margins), "neg_pct": 100 * sum(1 for m in margins if m < 0) / len(margins) if margins else None,
         "npr": sum(f.get("net_patient_revenue") or 0 for f in fins_), "uncomp": sum(f.get("uncompensated_care_cost") or 0 for f in fins_),
         "hac_n": sum(1 for p_ in pen_by.values() if p_.get("hac") == "Yes"), "hac_total": sum(v for _, v in hac_list),
         "hrrp_n": sum(1 for p_ in pen_by.values() if p_.get("hrrp_over")), "at_stake": sum(p_.get("at_stake") or 0 for p_ in pen_by.values()),
         "median_recommend": med(rec), "pi_yes": sum(1 for p in pis if p == "Yes"), "pi_n": len(pis),
         "unrated": sum(1 for h in summary if h["overall_rating_num"] is None), "median_measures": med([h["measures_published"] for h in summary]),
         "hpt_hosp": len(hpt_by)}
    put("/executive/", "executive.html", f"Executive analytics for {settings.state_name} hospitals | {settings.site_name}",
        f"Finance, Medicare price, payment-program, market and informatics analytics for {settings.state_name} hospital leaders.",
        k=k, peers=peers, hac_top=hac_list[:10], systems=marts.get("systems", []), hhi_top=hhi_top, leak=leak,
        hpt_types=_Counter(a["action"] for a in marts.get("hpt_all", [])).most_common(),
        value_pts=[(h.get("ip_price_index"), h.get("recommend_pct"), h["name"].title(), rural(h), h["url_path"]) for h in summary],
        fin_pts=[((fin_by.get(h["facility_id"]) or {}).get("occupancy_pct"), h.get("operating_margin"), h["name"].title(), rural(h), h["url_path"]) for h in summary],
        screener=sorted(summary, key=lambda h: h["name"]), svc_year=marts.get("svc_year"),
        tx_util=marts.get("tx_util", []), fin_tx=_fin_tx(marts.get("finance_trend", {})), tx_quality=_tx_quality_charts(marts.get("tx_quality", [])))
    put("/data-periods/", "data_periods.html", f"Data periods and history | {settings.site_name}",
        "Which period each figure on this site covers, when CMS released it, and which earlier periods you can compare.",
        tx_util=marts.get("tx_util", []), releases=marts.get("releases", []))

    runs = [r for r in marts.get("runs", []) if r.get("status") in ("success", "partial")][-10:][::-1]
    changes = list(reversed(marts.get("change_log", [])))[:300]
    put("/changes/", "changes.html", f"What changed | {settings.site_name}",
        f"Changes in {settings.state_name} hospital ratings and figures between Medicare data releases.",
        runs=runs, changes=changes)
    from xml.sax.saxutils import escape as xesc
    entries = "".join(
        f"<entry><title>{xesc(c['name'].title())}: {xesc(c['what'])}</title><id>tag:{xesc(sinfo['url'][8:])},{c['at'][:10]}:{xesc(c['facility_id'])}:{xesc(c['what'])}</id>"
        f"<updated>{c['at']}</updated><link href=\"{xesc(sinfo['url'] + c['url_path'])}\"/>"
        f"<summary>{xesc((c.get('old') or '–') + ' → ' + (c.get('new') or '–'))}</summary></entry>"
        for c in changes[:100])
    site.files["/feed.xml"] = (f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
        f"<title>{xesc(settings.site_name)}: what changed</title><id>{xesc(sinfo['url'])}/changes/</id>"
        f"<link href=\"{xesc(sinfo['url'])}/changes/\"/><updated>{marts['last_load'].get('built_at')}</updated>"
        f"{entries}</feed>").encode()

    risk_rows = [dict(r, h=hs_by_id[r["facility_id"]]) for r in marts.get("rural_risk", []) if r["facility_id"] in hs_by_id]
    put("/rural-access/", "rural_access.html", f"Rural access and closure risk in {settings.state_name} | {settings.site_name}",
        f"Financial warning signs for rural {settings.state_name} hospitals, Rural Emergency Hospital fit and counties with no hospital.",
        risk=risk_rows, no_er=marts.get("no_er_counties", []))
    site.files["/downloads/rural_risk.csv"] = to_csv(
        [dict(r, name=r["h"]["name"], county=r["h"]["county"], signals="; ".join(r["signals"])) for r in risk_rows],
        ["facility_id", "name", "county", "risk", "margin", "adc", "beds", "neg_years", "signals", "reh_fit"])
    put("/rural/", "rural.html", f"Rural and critical access hospitals in {settings.state_name} | {settings.site_name}",
        f"Critical access and rural emergency hospitals in {settings.state_name} with Medicare measures.",
        cah=[h for h in summary if h["critical_access"]], reh=[h for h in summary if h["rural_emergency"]])
    put("/ask/", "ask.html", f"Ask a question | {settings.site_name}",
        "Ask plain-English questions about Texas hospital prices and quality, answered from Medicare data.")
    put("/compare/", "compare.html", f"Compare hospitals | {settings.site_name}",
        "Compare up to six hospitals side by side.", domains=DOMAINS)

    source_list = "".join(
        (f'<li><a href="https://data.cms.gov/provider-data/dataset/{c.dataset_id}">{c.title}</a> ({c.dataset_id})</li>'
         if c.source == "pdc" else f'<li>{c.title}, latest data year (data.cms.gov)</li>')
        for c in load_dataset_config() if c.enabled)
    for key, (title, body) in PAGES.items():
        html = body.format(state_name=settings.state_name, site_name=settings.site_name,
                           contact_email=settings.contact_email, source_list=source_list)
        put(f"/{key}/", "page.html", f"{title} | {settings.site_name}", f"{title}: {settings.site_name}.",
            body=Markup(html))

    html404 = E.get_template("404.html").render(**{**common, "noindex": True}, path="/404.html",
                                                title=f"Page not found | {settings.site_name}", description="")
    site.files["/404.html"] = html404.encode()

    # ---- static assets, sitemap, robots
    for f in (HERE / "static").iterdir():
        site.files[f"/static/{f.name}"] = f.read_bytes()
    lastmod = stamp["loaded_iso"]
    site.files["/sitemap.xml"] = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n" +
        "".join(f"<url><loc>{sinfo['url']}{pre}{p}</loc><lastmod>{lastmod}</lastmod></url>\n"
                for p in pages for pre in ("", "/es")) +
        "</urlset>\n").encode()
    site.files["/robots.txt"] = (f"User-agent: *\nDisallow: /admin/\nDisallow: /data/\nAllow: /api/\n"
                                 f"Sitemap: {sinfo['url']}/sitemap.xml\n").encode()
    # ---- Spanish copy of every page (/es/...)
    from .translate import translate_page
    for p in list(site.files):
        if p.endswith(".html"):
            en_path = p[: -len("index.html")] if p.endswith("/index.html") else p
            site.files["/es" + p] = translate_page(site.files[p].decode(), en_path, sinfo["url"]).encode()
    from .translate import tr
    site.files["/data/measure_names_es.json"] = json.dumps(
        {m: tr(m) for m in sorted({r["plain_name"] for r in hm if r.get("plain_name")} |
                                  {h["hospital_type"] for h in summary if h.get("hospital_type")} |
                                  {label for _, label in DOMAINS} | {"Urban"})} | {"Rural": "Rural"}, ensure_ascii=False).encode()
    from .pages import PAGES_ES
    for key, (title, body) in PAGES_ES.items():
        html = body.format(state_name=settings.state_name, site_name=settings.site_name,
                           contact_email=settings.contact_email, source_list=source_list)
        en = E.get_template("page.html").render(**common, path=f"/{key}/", title=f"{title} | {settings.site_name}",
                                                description=f"{title}: {settings.site_name}.", body=Markup(html))
        site.files[f"/es/{key}/index.html"] = translate_page(en, f"/{key}/", sinfo["url"]).encode()
    site.page_count = len(pages)
    validate(site, marts)
    return site


def validate(site: Site, marts: dict) -> None:
    """Fail the run before publishing if the page count is wrong (validation rules)."""
    n_h = len(marts["hospital_summary"])
    if site.hospital_pages != n_h:
        raise ValueError(f"Rendered {site.hospital_pages} hospital pages for {n_h} hospitals")
    for p, b in site.files.items():
        stamp_word = b"Datos cargados" if p.startswith("/es/") else b"Data loaded"
        if p.endswith(".html") and stamp_word not in b and not p.endswith("/404.html"):
            raise ValueError(f"Page {p} is missing the data stamp")
