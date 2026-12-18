"""Board-ready PowerPoint deck for one hospital, built with python-pptx (native, editable charts)."""
from __future__ import annotations

import io

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.util import Emu, Inches, Pt

from rb.site import charts

BLUE = RGBColor(0x2A, 0x6F, 0xB0)
INK = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x5B, 0x65, 0x73)
GREEN = RGBColor(0x1D, 0x6B, 0x3A)
RED = RGBColor(0xA1, 0x32, 0x1B)
LIGHT = RGBColor(0xF3, 0xF6, 0xFA)


def _money(v):
    return charts.money(v) if v is not None else "n/a"


def _txt(slide, text, x, y, w, h, size=14, bold=False, color=INK, align=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    lines = text if isinstance(text, list) else [text]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = color
        if align:
            p.alignment = align
    return tb


def _title(prs, title, sub=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.12))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()
    _txt(s, title, 0.5, 0.3, 12.3, 0.7, 26, True)
    if sub:
        _txt(s, sub, 0.5, 0.95, 12.3, 0.5, 13, False, MUTED)
    return s


def _foot(s, text):
    _txt(s, text, 0.5, 7.0, 12.3, 0.4, 9, False, MUTED)


def _kpi(s, x, y, value, label, sub=None):
    box = s.shapes.add_shape(1, Inches(x), Inches(y), Inches(2.9), Inches(1.4))
    box.fill.solid()
    box.fill.fore_color.rgb = LIGHT
    box.line.color.rgb = RGBColor(0xE1, 0xE5, 0xEB)
    _txt(s, value, x + 0.15, y + 0.1, 2.6, 0.6, 24, True, BLUE)
    _txt(s, label, x + 0.15, y + 0.7, 2.6, 0.4, 11, False, INK)
    if sub:
        _txt(s, sub, x + 0.15, y + 1.0, 2.6, 0.35, 9, False, MUTED)


def _table(s, rows, x, y, w, col_w, header, size=11, color_col=None):
    shape = s.shapes.add_table(len(rows) + 1, len(header), Inches(x), Inches(y), Inches(w), Inches(0.32 * (len(rows) + 1)))
    t = shape.table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for j, hname in enumerate(header):
        c = t.cell(0, j)
        c.text = hname
        c.fill.solid()
        c.fill.fore_color.rgb = BLUE
        para = c.text_frame.paragraphs[0]
        para.font.size, para.font.bold, para.font.color.rgb = Pt(size), True, RGBColor(0xFF, 0xFF, 0xFF)
    for i, r in enumerate(rows, 1):
        for j, v in enumerate(r):
            c = t.cell(i, j)
            c.text = "" if v is None else str(v)
            c.fill.solid()
            c.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if i % 2 else LIGHT
            para = c.text_frame.paragraphs[0]
            para.font.size, para.font.color.rgb = Pt(size), INK
            if color_col is not None and j == color_col:
                para.font.color.rgb = GREEN if v == "Better" else (RED if v == "Worse" else MUTED)
                para.font.bold = v in ("Better", "Worse")
    return shape


def _chart(s, kind, cats, series, x, y, w, h, number_format="#,##0", legend=False, title=None):
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals in series:
        cd.add_series(name, vals)
    gf = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_legend = legend
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(10)
    ch.font.size = Pt(10)
    if title:
        ch.has_title = True
        ch.chart_title.text_frame.text = title
        ch.chart_title.text_frame.paragraphs[0].font.size = Pt(12)
        ch.chart_title.text_frame.paragraphs[0].font.bold = True
    ch.value_axis.tick_labels.number_format = number_format
    ch.value_axis.tick_labels.number_format_is_linked = False
    ch.value_axis.major_gridlines.format.line.color.rgb = RGBColor(0xE6, 0xEA, 0xF0)
    palette = [BLUE, RGBColor(0x8A, 0x94, 0xA3)]
    for i, ser in enumerate(ch.series):
        if kind in (XL_CHART_TYPE.LINE_MARKERS, XL_CHART_TYPE.LINE):
            ser.format.line.color.rgb = palette[i % 2]
            ser.format.line.width = Emu(28575)
            ser.smooth = False
        else:
            ser.format.fill.solid()
            ser.format.fill.fore_color.rgb = palette[i % 2]
    return ch


def build_deck(h, fin, ctx, stamp, site_name, site_url, state_name) -> bytes:
    """ctx: the hospital's page context (peer_table, opp, opp_total, util, fin_years, spark, pen, mkt, ana)."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    name = h["name"].title()
    src = f"Source: public CMS data compiled by {site_name} ({site_url}{h['url_path']}), data loaded {stamp['loaded']}."

    # 1. title
    s = prs.slides.add_slide(prs.slide_layouts[6])
    band = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
    band.fill.solid()
    band.fill.fore_color.rgb = BLUE
    band.line.fill.background()
    white = RGBColor(0xFF, 0xFF, 0xFF)
    _txt(s, name, 0.8, 2.3, 11.5, 1.2, 40, True, white)
    _txt(s, f"{(h.get('city') or '').title()}, {state_name} · {h.get('hospital_type') or ''} · "
            f"{charts.fmt(h.get('beds')) + ' beds' if h.get('beds') else ''}", 0.8, 3.5, 11.5, 0.6, 18, False, white)
    _txt(s, "Board briefing: quality, finances, peers and opportunities", 0.8, 4.2, 11.5, 0.6, 18, False, white)
    _txt(s, f"Data loaded {stamp['loaded']} · CMS release {stamp['release']}", 0.8, 6.5, 11.5, 0.5, 12, False, white)

    # 2. at a glance
    s = _title(prs, "At a glance", f"{name} against its 10 closest peer hospitals in {state_name}")
    pt = {r["label"]: r for r in ctx.get("peer_table", [])}
    kp = [
        (charts.fmt(h.get("overall_rating_num"), "stars") if h.get("overall_rating_num") else "Not rated", "Overall star rating", "Overall star rating"),
        (charts.fmt(h.get("recommend_pct"), "percent"), "Would definitely recommend", "Patients who would definitely recommend"),
        (charts.fmt(h.get("readmission_rate"), "percent"), "Hospital-wide readmission rate", "Hospital-wide readmission rate"),
        (charts.fmt((fin or {}).get("operating_margin"), "percent"), "Operating margin", "Operating margin"),
        (_money((fin or {}).get("net_patient_revenue")), "Net patient revenue", None),
        (charts.fmt(h.get("medicare_discharges")), "Medicare discharges", None),
    ]
    for i, (v, label, key) in enumerate(kp):
        r = pt.get(key) if key else None
        sub = None
        if r and r.get("med") is not None:
            sub = f"Peer median {_pf(r['med'], r['unit'])}" + (f" · {r['verdict']}" if r.get("verdict") else "")
        _kpi(s, 0.5 + (i % 3) * 4.2, 1.7 + (i // 3) * 1.8, v, label, sub)
    _foot(s, src)

    # 3. peers
    if ctx.get("peer_table"):
        s = _title(prs, "Against peer hospitals", "Peers: same kind of hospital, closest in size, location, patient risk and payer mix")
        rows = [[r["label"], _pf(r["v"], r["unit"]), _pf(r["med"], r["unit"]), _pf(r["best"], r["unit"]) if r["best"] is not None else "", r["verdict"]]
                for r in ctx["peer_table"]]
        _table(s, rows, 0.5, 1.5, 12.3, [5.3, 1.8, 1.8, 2.0, 1.4], ["Measure", "This hospital", "Peer median", "Best quarter", "Against peers"], 11, 4)
        peers = ", ".join(p["h"]["name"].title() for p in ctx.get("peer_list", [])[:10])
        _foot(s, f"Peers: {peers}"[:400])

    # 4. trends
    util = ctx.get("util") or []
    fy = ctx.get("fin_years") or []
    if len(util) >= 2 or len(fy) >= 2:
        s = _title(prs, "Trends", "Medicare volume by calendar year and operating margin by fiscal year")
        if len(util) >= 2:
            _chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [u["year"] for u in util],
                   [("Medicare inpatient discharges", [u["discharges"] or 0 for u in util])], 0.5, 1.5, 6.0, 4.8, title="Medicare inpatient discharges")
        if len(fy) >= 2:
            _chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [f["fy_end"][:4] for f in fy],
                   [("Operating margin", [(f.get("operating_margin") or 0) / 100 for f in fy])], 6.9, 1.5, 6.0, 4.8,
                   number_format="0%", title="Operating margin by fiscal year")
        _foot(s, src)

    # 5. quality trends
    spark = [x for x in ctx.get("spark", []) if len(x["points"]) >= 3][:2]
    if spark:
        s = _title(prs, "Quality over time", f"By CMS collection period; grey is the {state_name} average for the same release")
        for i, sp in enumerate(spark):
            pts = sp["points"]
            cats = [(p.get("pe") or p["release"])[:7] for p in pts]
            ser = [("This hospital", [p["v"] for p in pts])]
            if all(p.get("tx") is not None for p in pts):
                ser.append((f"{state_name} average", [p["tx"] for p in pts]))
            fmtc = "0%" if False else ("0.0" if sp["unit"] in ("stars", "ratio", "") else "0")
            _chart(s, XL_CHART_TYPE.LINE_MARKERS, cats, ser, 0.5 + i * 6.4, 1.5, 6.0, 4.8, fmtc, legend=True, title=sp["plain_name"])
        _foot(s, src)

    # 6. opportunity
    if ctx.get("opp"):
        s = _title(prs, "Financial opportunity", "Rough yearly dollars at the peer median. Estimates from public data to start a discussion, not a forecast")
        f = {"los": 0.30, "share": 0.25}
        rows = []
        for r in ctx["opp"]:
            now = (f"{r['now']} above expected" if r["key"] == "hrrp" else ("Penalized" if r["key"] == "hac" else _pf(r["now"], r["unit"])))
            tgt = "No penalty" if r["key"] in ("hrrp", "hac") else _pf(r["median"], r["unit"])
            rows.append([r["label"], now, tgt, _money((r["gross_median"] or 0) * f.get(r["key"], 1))])
        rows.append(["Total", "", "", _money(ctx.get("opp_total"))])
        _table(s, rows, 0.5, 1.6, 12.3, [5.8, 2.3, 2.2, 2.0], ["Opportunity", "Now", "Peer median", "Yearly gain"], 13)
        _foot(s, "Assumes 30% of inpatient cost varies with patient days and 25% margin on added revenue. Change these on the "
                 f"benchmark report: {site_url}{h['url_path']}report/#opportunity")

    # 7. payment programs and market
    pen, mkt, ana = ctx.get("pen") or {}, ctx.get("mkt") or {}, ctx.get("ana") or {}
    s = _title(prs, "Medicare payment programs and market", None)
    rows = [["Medicare inpatient payments", _money(pen.get("base"))],
            ["Hospital-acquired condition 1% cut", pen.get("hac") or "Not available"],
            ["Readmission conditions above expected", f"{len(pen.get('hrrp_over') or [])} of {pen.get('hrrp_count') or 0}"],
            ["Value-based purchasing score (of 100)", charts.fmt(pen.get("vbp"))],
            ["Payments tied to quality programs (up to 6%)", _money(pen.get("at_stake"))],
            ["Medicare inpatient price index (state median = 1.00)", charts.fmt(ana.get("ip_index"), "ratio")],
            ["Share of home county's Medicare cases", charts.fmt(ana.get("home_share"), "percent")],
            ["Reported Medicare cases (service area file)", charts.fmt(mkt.get("cases"))]]
    _table(s, rows, 0.5, 1.4, 9.0, [6.3, 2.7], ["Item", "Value"], 12)
    _foot(s, src)

    # 8. notes
    s = _title(prs, "About this briefing")
    _txt(s, ["All figures are public CMS data: Provider Data Catalog quality measures, Medicare cost reports "
             "(self-reported, unaudited), Medicare inpatient and outpatient utilization files, Hospital Service Area file "
             "and Provider of Services file.",
             "Quality measures cover rolling 12 to 36 month periods; Medicare utilization covers calendar years. CMS publishes no monthly hospital data.",
             "Peers and opportunity estimates are computed by the site; see the methodology page.",
             f"Full detail and downloads: {site_url}{h['url_path']}"], 0.5, 1.5, 12.3, 5, 14)
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _pf(v, unit):
    if v is None:
        return "n/a"
    if unit == "money":
        return charts.money(v)
    if unit == "days1":
        return f"{v:.1f}"
    if unit == "percent":
        return f"{v:.1f}%"
    if unit == "stars":
        return f"{v:g} stars"
    return charts.fmt(v, unit)
