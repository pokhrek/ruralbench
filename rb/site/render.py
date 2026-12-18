"""Static site generator. Renders every page from the reporting tables (rb_mart)."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup

from rb.common.config import Settings, load_dataset_config
from rb.marts.build import DOMAINS, FIN_METRICS, HEADLINE
from rb.site import charts
from rb.site.pages import PAGES

HERE = Path(__file__).resolve().parent
FIXED_PAGES = ["/", "/hospitals/", "/rural/", "/measures/", "/compare/", "/counties/", "/cities/", "/finance/", "/drg/"] + \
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


def env() -> Environment:
    e = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html"]),
                    undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    e.filters["fmt"] = charts.fmt
    e.filters["d_short"] = _d_short
    e.filters["money"] = charts.money
    e.globals.update(bar=charts.compare_bar, dist=charts.distribution, stars=charts.stars)
    return e


def render_site(marts: dict, settings: Settings) -> Site:
    E = env()
    site = Site()
    summary = marts["hospital_summary"]
    hm = marts["hospital_measure"]
    ss = marts["state_summary"]
    stamp = _stamp(marts["last_load"])
    asset_v = stamp["loaded_iso"].replace("-", "")
    sinfo = {"name": settings.site_name, "url": settings.site_url.rstrip("/"), "state": settings.state,
             "state_name": settings.state_name}
    common = {"site": sinfo, "stamp": stamp, "asset_v": asset_v, "noindex": False}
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

    # ---- hospital pages + JSON
    for h in summary:
        fin = fin_by.get(h["facility_id"])
        drgs = sorted(drg_by.get(h["facility_id"], []), key=lambda r: -(r["discharges"] or 0))[:12]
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
        put(h["url_path"], "hospital.html", f"{h['name'].title()}, {(h['city'] or '').title()} | {settings.site_name}",
            desc, h=h, sections=sections, tiles=tiles, sources=sources, fn_overall=fn_overall,
            fin=fin, peer=fin_medians.get(fin["bed_band"], {}) if fin else {}, texas_fin=fin_medians["Texas"],
            fin_metrics=FIN_METRICS, inp=inp_by.get(h["facility_id"]), inp_median=marts.get("inp_median"),
            drgs=drgs, inp_year=inp_year,
            jsonld=Markup(json.dumps(jsonld).replace("</", "<\\/")))
        site.files[f"/data/hospital/{h['facility_id']}.json"] = json.dumps({
            "id": h["facility_id"], "name": h["name"].title(), "url": h["url_path"],
            "overall_rating": h["overall_rating_num"],
            "measures": [{"id": r["measure_id"], "name": r["plain_name"], "unit": r["unit"], "v": r["value_num"],
                          "tx": r["tx_value"], "nat": r["national_value"], "order": r["display_order"]}
                         for r in rows]}, separators=(",", ":")).encode()
    site.hospital_pages = len(summary)
    site.files["/data/hospitals.json"] = json.dumps(
        [{"id": h["facility_id"], "name": h["name"].title(), "city": (h["city"] or "").title()} for h in summary],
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
                g=g, hs=[hs_by_id[i] for i in ids if i in hs_by_id])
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
        drgs=marts.get("drg_summary", []), inp_year=inp_year)
    for d in marts.get("drg_summary", []):
        put(f"/drg/{d['drg_code']}/", "drg.html", f"DRG {d['drg_code']} {d['drg_desc'].capitalize()} in {settings.state_name} | {settings.site_name}",
            f"{d['drg_desc'].capitalize()}: Medicare discharges and payments at {settings.state_name} hospitals.",
            d=d, rows=sorted(drg_rows[d["drg_code"]], key=lambda r: -(r["discharges"] or 0)), inp_year=inp_year)

    put("/rural/", "rural.html", f"Rural and critical access hospitals in {settings.state_name} | {settings.site_name}",
        f"Critical access and rural emergency hospitals in {settings.state_name} with Medicare measures.",
        cah=[h for h in summary if h["critical_access"]], reh=[h for h in summary if h["rural_emergency"]])
    put("/compare/", "compare.html", f"Compare hospitals | {settings.site_name}",
        "Compare up to four hospitals side by side.")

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
        "".join(f"<url><loc>{sinfo['url']}{p}</loc><lastmod>{lastmod}</lastmod></url>\n" for p in pages) +
        "</urlset>\n").encode()
    site.files["/robots.txt"] = (f"User-agent: *\nDisallow: /admin/\nDisallow: /data/\n"
                                 f"Sitemap: {sinfo['url']}/sitemap.xml\n").encode()
    site.page_count = len(pages)
    validate(site, marts)
    return site


def validate(site: Site, marts: dict) -> None:
    """Fail the run before publishing if the page count is wrong (validation rules)."""
    n_h = len(marts["hospital_summary"])
    if site.hospital_pages != n_h:
        raise ValueError(f"Rendered {site.hospital_pages} hospital pages for {n_h} hospitals")
    for p, b in site.files.items():
        if p.endswith(".html") and b"Data loaded" not in b and p != "/404.html":
            raise ValueError(f"Page {p} is missing the data stamp")
