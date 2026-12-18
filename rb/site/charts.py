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
