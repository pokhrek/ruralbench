"""Value parsing. Published text is always kept; numbers are parsed beside it.
Suppressed or missing values parse to None, never to zero (WEB-5, LEG-3)."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import date, datetime

NOT_PUBLISHED = {"", "not available", "not applicable", "n/a", "na", "--", "*"}
_num = re.compile(r"^[\s$]*([-+]?\d[\d,]*\.?\d*|[-+]?\.\d+)\s*%?\s*$")


def parse_number(text: str | None) -> float | None:
    if text is None:
        return None
    t = str(text).strip()
    if t.lower() in NOT_PUBLISHED:
        return None
    m = _num.match(t)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def parse_date(text: str | None) -> str | None:
    """CMS dates are MM/DD/YYYY. Returns ISO yyyy-mm-dd or None."""
    if not text:
        return None
    t = text.strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(t, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def footnote_codes(text: str | None) -> list[str]:
    if not text:
        return []
    return [c.strip() for c in re.split(r"[,;]", str(text)) if c.strip()]


def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t.lower()).strip("-")
    return re.sub(r"-{2,}", "-", t) or "item"


def row_hash(row: dict, exclude: tuple[str, ...] = ("row_hash", "last_changed_run_id", "last_changed_at")) -> str:
    payload = {k: row[k] for k in sorted(row) if k not in exclude}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def today_iso() -> str:
    return date.today().isoformat()
