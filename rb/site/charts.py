"""Inline SVG charts, drawn at build time (WEB-3). No chart library, no script."""
from __future__ import annotations

from markupsafe import Markup, escape


def fmt(v, unit: str = "") -> str:
    if v is None:
        return "Not available"
    if unit == "percent":
        return f"{v:.0f}%" if float(v).is_integer() else f"{v:.1f}%"
    if unit == "stars":
        n = int(v)
        return f"{n} star" + ("" if n == 1 else "s")
    if unit == "money":
        return money(v)
    if unit == "days":
        return f"{v:,.0f}"
    if unit == "minutes":
        return f"{v:.0f} min"
    if unit in ("ratio",):
        return f"{v:.2f}"
    if float(v).is_integer():
        return f"{int(v):,}"
    return f"{v:,.1f}" if abs(v) >= 10 else f"{v:.2f}"


def compare_bar(value, tx, nat, unit: str = "", width: int = 320) -> Markup:
    """A bar for the hospital value with tick markers for Texas (T) and national (N)."""
    vals = [v for v in (value, tx, nat) if v is not None]
    if value is None or not vals:
        return Markup("")
    hi = max(vals) * 1.15 or 1
    if unit == "percent":
        hi = max(hi, 100) if max(vals) > 60 else hi
    if unit == "stars":
        hi = 5
    sx = lambda v: 4 + (width - 8) * (v / hi if hi else 0)
    parts = [f'<svg class="bar" viewBox="0 0 {width} 34" width="{width}" height="34" role="img" '
             f'aria-label="{escape(f"This hospital {fmt(value, unit)}; Texas {fmt(tx, unit)}; national {fmt(nat, unit)}")}">',
             f'<rect x="4" y="9" width="{width-8}" height="12" rx="2" class="track"/>',
             f'<rect x="4" y="9" width="{max(sx(value)-4, 1):.1f}" height="12" rx="2" class="fill"/>']
    for v, label, cls in ((tx, "T", "mk-tx"), (nat, "N", "mk-nat")):
        if v is not None:
            x = sx(v)
            parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="4" y2="26" class="{cls}"/>'
                         f'<text x="{x:.1f}" y="33" class="{cls}-t" text-anchor="middle">{label}</text>')
    parts.append("</svg>")
    return Markup("".join(parts))


def distribution(items: list[tuple[str, int]], width: int = 440) -> Markup:
    """Horizontal bars, e.g. the star-rating distribution."""
    if not items:
        return Markup("")
    mx = max(n for _, n in items) or 1
    row_h = 26
    h = row_h * len(items) + 4
    out = [f'<svg class="dist" viewBox="0 0 {width} {h}" width="100%" role="img" '
           f'aria-label="{escape("; ".join(f"{k}: {n}" for k, n in items))}">']
    for i, (label, n) in enumerate(items):
        y = i * row_h + 2
        w = (width - 230) * n / mx
        out.append(f'<text x="0" y="{y+16}" class="lbl">{escape(label)}</text>'
                   f'<rect x="180" y="{y+4}" width="{max(w,1):.1f}" height="16" rx="2" class="fill"/>'
                   f'<text x="{180+w+6:.1f}" y="{y+16}" class="val">{n}</text>')
    out.append("</svg>")
    return Markup("".join(out))


def stars(n) -> Markup:
    if n is None:
        return Markup('<span class="na">Not available</span>')
    n = int(n)
    return Markup(f'<span class="stars" aria-label="{n} out of 5 stars">{"★"*n}<span class="off">{"★"*(5-n)}</span></span>')


def money(v) -> str:
    if v is None:
        return "Not available"
    a = abs(v)
    sign = "-" if v < 0 else ""
    if a >= 1e9:
        return f"{sign}${a/1e9:.2f}B"
    if a >= 1e6:
        return f"{sign}${a/1e6:.1f}M"
    if a >= 1e4:
        return f"{sign}${a/1e3:.0f}K"
    return f"{sign}${a:,.0f}"


def trend(points: list[tuple[str, float | None]], unit: str = "", width: int = 320, height: int = 90) -> Markup:
    """Small column chart for a few periods (e.g. operating margin by fiscal year). Handles negatives."""
    pts = [(lbl, v) for lbl, v in points if v is not None]
    if len(pts) < 2:
        return Markup("")
    vals = [v for _, v in pts]
    hi, lo = max(max(vals), 0), min(min(vals), 0)
    span = (hi - lo) or 1
    n = len(pts)
    bw = (width - 10) / n
    zero = 8 + (height - 30) * hi / span
    out = [f'<svg class="trend" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
           f'aria-label="{escape("; ".join(f"{l}: {fmt(v, unit)}" for l, v in pts))}">',
           f'<line x1="4" x2="{width-4}" y1="{zero:.1f}" y2="{zero:.1f}" class="axis"/>']
    for i, (lbl, v) in enumerate(pts):
        h = (height - 30) * abs(v) / span
        x = 6 + i * bw
        y = zero - h if v >= 0 else zero
        cls = "fill" if v >= 0 else "neg"
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw-6:.1f}" height="{max(h,1):.1f}" class="{cls}"/>'
                   f'<text x="{x+(bw-6)/2:.1f}" y="{height-12}" text-anchor="middle">{escape(lbl)}</text>'
                   f'<text x="{x+(bw-6)/2:.1f}" y="{height-1}" text-anchor="middle" class="val">{escape(fmt(v, unit))}</text>')
    out.append("</svg>")
    return Markup("".join(out))


def scatter(points, xlabel: str, ylabel: str, xfmt: str = "", yfmt: str = "", width: int = 760, height: int = 420,
            xref=None, yref=None, legend=(("Urban", "u"), ("Rural", "r"))) -> Markup:
    """Dots: (x, y, label, cls, url). Reference lines at xref/yref split the plot into quadrants.
    Each dot is a link with a tooltip (SVG title)."""
    from markupsafe import escape
    pts = [p for p in points if p[0] is not None and p[1] is not None]
    if not pts:
        return Markup("")
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    lo = lambda v: v[int(len(v) * 0.04)]
    hi = lambda v: v[min(len(v) - 1, int(len(v) * 0.96))]
    x0, x1, y0, y1 = lo(xs), hi(xs), lo(ys), hi(ys)
    if x1 == x0: x1 = x0 + 1
    if y1 == y0: y1 = y0 + 1
    L, R, T, B = 56, 16, 14, 44
    W, H = width - L - R, height - T - B
    sx = lambda v: L + (min(max(v, x0), x1) - x0) / (x1 - x0) * W
    sy = lambda v: T + H - (min(max(v, y0), y1) - y0) / (y1 - y0) * H
    f = lambda v, u: fmt(v, u) if u else (f"{v:.2f}" if abs(v) < 10 else f"{v:,.0f}")
    out = [f'<svg class="scatter" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(ylabel)} against {escape(xlabel)}">']
    for i in range(5):
        gy = y0 + (y1 - y0) * i / 4
        out.append(f'<line class="grid" x1="{L}" x2="{L+W}" y1="{sy(gy):.1f}" y2="{sy(gy):.1f}"/>'
                   f'<text class="ax" x="{L-6}" y="{sy(gy)+4:.1f}" text-anchor="end">{escape(f(gy, yfmt))}</text>')
        gx = x0 + (x1 - x0) * i / 4
        out.append(f'<text class="ax" x="{sx(gx):.1f}" y="{T+H+16}" text-anchor="middle">{escape(f(gx, xfmt))}</text>')
    if xref is not None and x0 < xref < x1:
        out.append(f'<line class="ref" x1="{sx(xref):.1f}" x2="{sx(xref):.1f}" y1="{T}" y2="{T+H}"/>')
    if yref is not None and y0 < yref < y1:
        out.append(f'<line class="ref" x1="{L}" x2="{L+W}" y1="{sy(yref):.1f}" y2="{sy(yref):.1f}"/>')
    out.append(f'<text class="axl" x="{L+W/2}" y="{height-6}" text-anchor="middle">{escape(xlabel)}</text>'
               f'<text class="axl" transform="translate(14 {T+H/2}) rotate(-90)" text-anchor="middle">{escape(ylabel)}</text>')
    for x, y, label, cls, url in pts:
        tip = f"{label}: {xlabel} {f(x, xfmt)}, {ylabel} {f(y, yfmt)}"
        out.append(f'<a href="{escape(url)}"><circle class="dot {cls}" cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4.5">'
                   f'<title>{escape(tip)}</title></circle></a>')
    out.append("</svg>")
    leg = "".join(f'<span class="lg"><i class="dot-key {c}"></i>{escape(n)}</span>' for n, c in legend)
    return Markup(f'<figure class="chart">{"".join(out)}<figcaption class="legend">{leg}</figcaption></figure>')


def line(points, unit: str = "", width: int = 300, height: int = 120, ref_label: str = "Texas average",
         self_label: str = "This hospital", legend: bool = True) -> Markup:
    """Line over time: points are dicts with x (label for the axis), v (value), tx (reference value or None)
    and tip (tooltip text). The reference series is dashed grey. Axis text is numbers and years only, so it
    reads the same in every language; the legend sits outside the SVG so it can be translated."""
    pts = [p for p in points if p.get("v") is not None]
    if len(pts) < 2:
        return Markup("")
    vals = [p["v"] for p in pts] + [p["tx"] for p in pts if p.get("tx") is not None]
    lo, hi = min(vals), max(vals)
    if unit == "stars":
        lo, hi = 1, 5
    elif unit == "percent":
        pad = max((hi - lo) * 0.15, 1)
        lo, hi = max(0, lo - pad), min(100, hi + pad)
    else:
        pad = (hi - lo) * 0.15 or abs(hi) * 0.1 or 1
        lo, hi = lo - pad, hi + pad
    L, R, T, B = 40, 10, 8, 20
    W, H = width - L - R, height - T - B
    n = len(pts)
    sx = lambda i: L + (W * i / (n - 1))
    sy = lambda v: T + H - (v - lo) / ((hi - lo) or 1) * H
    tick = lambda v: (f"{v:.0f}" if unit in ("stars", "percent") or abs(v) >= 10 else f"{v:.2f}")
    out = [f'<svg class="line" viewBox="0 0 {width} {height}" role="img" aria-label="'
           f'{escape("; ".join(p.get("tip") or "" for p in pts))}">']
    for gv in (lo, (lo + hi) / 2, hi):
        out.append(f'<line class="grid" x1="{L}" x2="{L+W}" y1="{sy(gv):.1f}" y2="{sy(gv):.1f}"/>'
                   f'<text class="ax" x="{L-5}" y="{sy(gv)+3.5:.1f}" text-anchor="end">{escape(tick(gv))}</text>')
    years = [str(p["x"])[:4] for p in pts]
    shown = set()
    for i in (0, n // 2, n - 1):
        if years[i] not in shown:
            shown.add(years[i])
            anchor = "start" if i == 0 else ("end" if i == n - 1 else "middle")
            out.append(f'<text class="ax" x="{sx(i):.1f}" y="{height-5}" text-anchor="{anchor}">{years[i]}</text>')
    txp = [(i, p["tx"]) for i, p in enumerate(pts) if p.get("tx") is not None]
    if len(txp) >= 2:
        out.append('<polyline class="ref" points="' + " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, v in txp) + '"/>')
    out.append('<polyline class="ln" points="' + " ".join(f"{sx(i):.1f},{sy(p['v']):.1f}" for i, p in enumerate(pts)) + '"/>')
    for i, p in enumerate(pts):
        r = 4 if i == n - 1 else 2.5
        out.append(f'<g class="pt"><circle class="hit" cx="{sx(i):.1f}" cy="{sy(p["v"]):.1f}" r="9"/>'
                   f'<circle class="dot" cx="{sx(i):.1f}" cy="{sy(p["v"]):.1f}" r="{r}"/>'
                   f'<title>{escape(p.get("tip") or "")}</title></g>')
    out.append("</svg>")
    leg = ""
    if legend:
        leg = (f'<figcaption class="legend"><span class="lg"><i class="ln-key"></i>{escape(self_label)}</span>'
               + (f'<span class="lg"><i class="ln-key ref"></i>{escape(ref_label)}</span>' if len(txp) >= 2 else "")
               + "</figcaption>")
    return Markup(f'<figure class="chart line-chart">{"".join(out)}{leg}</figure>')
