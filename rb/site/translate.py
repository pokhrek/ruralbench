"""Make the Spanish (/es/) copy of every rendered English page.

Text nodes and a few attributes are translated by exact lookup in i18n_es.ES; dates, star counts and
similar strings by pattern. Names of hospitals, places and CMS's official DRG titles are left as published.
Internal links are rewritten to the /es/ copy; data files, the API and static assets are shared."""
from __future__ import annotations

import functools
import html
import re

from .i18n_es import ES, MONTHS, PATTERNS

SHARED = ("/static/", "/data/", "/api/", "/downloads/files/", "/feed.xml", "/admin", "/sitemap", "/robots", "/es/")
_TEXT = re.compile(r">([^<>]+)<")
_ATTR = re.compile(r'\b(title|aria-label|placeholder|alt|content|data-label)="([^"]*)"')
_HREF = re.compile(r'\b(href|action)="(/[^"]*)"')
_SKIP_BLOCK = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>|<svg\b.*?</svg>)", re.S)
_MON = "|".join(MONTHS)
_DATE_RANGE = re.compile(rf"\b({_MON}) (\d{{4}})\b")
_DATE_FULL = re.compile(rf"\b(\d{{1,2}}) ({_MON}) (\d{{4}})\b")
_RANGE = re.compile(rf"\b({_MON}) (\d{{4}}) to ({_MON}) (\d{{4}})\b")
_PAT = [(re.compile(p), r) for p, r in PATTERNS]


def es_path(path: str) -> str:
    return "/es" + path


def _months(s: str) -> str:
    s = _RANGE.sub(r"\1 \2 a \3 \4", s)
    s = _DATE_FULL.sub(lambda m: f"{m.group(1)} {MONTHS[m.group(2)]} {m.group(3)}", s)
    return _DATE_RANGE.sub(lambda m: f"{MONTHS[m.group(1)]} {m.group(2)}", s)


@functools.lru_cache(maxsize=None)
def tr(s: str) -> str:
    """Translate one string (unescaped). Returns the input when nothing matches."""
    key = " ".join(s.split())
    if not key:
        return s
    if key in ES:
        out = ES[key]
    else:
        out = key
        hit = False
        for rx, rep in _PAT:
            new = rx.sub(rep if isinstance(rep, str) else (lambda m, f=rep: f(m, tr)), out)
            if new != out:
                out, hit = new, True
        out2 = _months(out)
        if out2 == key:
            return s
        out = out2
    lead = s[: len(s) - len(s.lstrip())]
    trail = s[len(s.rstrip()):]
    return lead + out + trail


def _text(m: re.Match) -> str:
    raw = m.group(1)
    if not raw.strip():
        return m.group(0)
    t = tr(html.unescape(raw))
    return ">" + html.escape(t, quote=False) + "<"


def _attr(m: re.Match) -> str:
    name, val = m.group(1), m.group(2)
    if name == "content" and (val.startswith("width=") or val in ("noindex",)):
        return m.group(0)
    return f'{name}="{html.escape(tr(html.unescape(val)))}"'


def _href(m: re.Match) -> str:
    attr, url = m.group(1), m.group(2)
    if url.startswith(SHARED) or url.startswith("//") or re.search(r"\.(csv|json|xml|txt|png|svg|zip|pptx)(\?|#|$)", url):
        return m.group(0)
    return f'{attr}="{es_path(url)}"'


def translate_page(page: str, path: str, base_url: str) -> str:
    """page: English HTML; path: the English page path (e.g. /hospitals/)."""
    parts = _SKIP_BLOCK.split(page)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:  # script/style/svg: translate only svg titles and aria labels
            if part.startswith("<svg"):
                part = re.sub(r"<title>([^<]*)</title>", lambda m: "<title>" + html.escape(tr(html.unescape(m.group(1))), quote=False) + "</title>", part)
                part = _ATTR.sub(_attr, part)
            out.append(part)
            continue
        part = _HREF.sub(_href, part)
        part = _ATTR.sub(_attr, part)
        part = _TEXT.sub(_text, part)
        out.append(part)
    s = "".join(out)
    s = s.replace('<html lang="en">', '<html lang="es">', 1)
    s = s.replace(f'<link rel="canonical" href="{base_url}{path}">', f'<link rel="canonical" href="{base_url}/es{path}">', 1)
    s = re.sub(r'<a class="lang-switch"[^>]*>[^<]*</a>',
               f'<a class="lang-switch" hreflang="en" lang="en" href="{path}">English</a>', s, count=1)
    return s
