"""Email alerts when CMS publishes new results for a hospital a visitor follows.

Off unless RB_ALERTS_ENABLED=1 and SMTP settings are present (RB_SMTP_HOST, RB_SMTP_PORT, RB_SMTP_USER,
RB_SMTP_PASSWORD, RB_ALERTS_FROM). Double opt-in: nothing is sent except the confirmation until the
visitor clicks the link. Every email carries a one-click unsubscribe link. Only the email address,
the hospital ID, the language and the tokens are stored, in ops.alert_subscription. Addresses are
never published, shared or used for anything else."""
from __future__ import annotations

import hashlib
import os
import re
import secrets
import smtplib
import threading
from datetime import datetime, timezone
from email.message import EmailMessage

TABLE = "ops.alert_subscription"
MAX_PER_EMAIL = 10
EMAIL_RX = re.compile(r"^[^@\s<>]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,}$")
_lock = threading.Lock()


def enabled() -> bool:
    return os.environ.get("RB_ALERTS_ENABLED") == "1" and bool(os.environ.get("RB_SMTP_HOST")) and bool(os.environ.get("RB_ALERTS_FROM"))


def _send(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = os.environ["RB_ALERTS_FROM"]
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(os.environ["RB_SMTP_HOST"], int(os.environ.get("RB_SMTP_PORT", "587")), timeout=30) as s:
        s.starttls()
        if os.environ.get("RB_SMTP_USER"):
            s.login(os.environ["RB_SMTP_USER"], os.environ.get("RB_SMTP_PASSWORD", ""))
        s.send_message(msg)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def subscribe(store, site_url: str, email: str, facility_id: str, hospital_name: str, lang: str = "en") -> str:
    """Stores a pending subscription and sends the confirmation email. Returns 'sent', 'invalid' or 'limit'."""
    email = email.strip().lower()
    if not EMAIL_RX.match(email) or not re.fullmatch(r"\d{6}|[0-9A-Z]{6}", facility_id or ""):
        return "invalid"
    with _lock:
        rows = store.read(TABLE)
        mine = [r for r in rows if r["email"] == email and r["status"] != "unsubscribed"]
        if len(mine) >= MAX_PER_EMAIL:
            return "limit"
        old = next((r for r in mine if r["facility_id"] == facility_id), None)
        if old and old["status"] == "confirmed":
            return "sent"
        tok = secrets.token_urlsafe(24)
        row = {"id": hashlib.sha256(tok.encode()).hexdigest()[:16], "email": email, "facility_id": facility_id,
               "lang": "es" if lang == "es" else "en", "status": "pending", "confirm_token": tok,
               "unsub_token": secrets.token_urlsafe(24), "created_at": _now(), "confirmed_at": None, "last_sent_release": None}
        rows = [r for r in rows if not (r["email"] == email and r["facility_id"] == facility_id)] + [row]
        store.write(TABLE, rows)
    es = row["lang"] == "es"
    link = f"{site_url}/alerts/api/confirm?t={tok}"
    _send(email, ("Confirme sus alertas de " if es else "Confirm your alerts for ") + hospital_name,
          (f"Alguien (esperamos que usted) pidió alertas por correo cuando CMS publique resultados nuevos de {hospital_name}.\n\n"
           f"Confirme aquí: {link}\n\nSi no fue usted, ignore este mensaje y no recibirá nada más.\n" if es else
           f"Someone (hopefully you) asked for an email when CMS publishes new results for {hospital_name}.\n\n"
           f"Confirm here: {link}\n\nIf this wasn't you, ignore this message and you won't hear from us again.\n"))
    return "sent"


def confirm(store, token: str) -> bool:
    with _lock:
        rows = store.read(TABLE)
        hit = False
        for r in rows:
            if token and r.get("confirm_token") == token and r["status"] == "pending":
                r["status"], r["confirmed_at"], hit = "confirmed", _now(), True
        if hit:
            store.write(TABLE, rows)
    return hit


def unsubscribe(store, token: str) -> bool:
    with _lock:
        rows = store.read(TABLE)
        hit = False
        for r in rows:
            if token and r.get("unsub_token") == token:
                r["status"], r["email"], hit = "unsubscribed", "", True  # the address is erased
        if hit:
            store.write(TABLE, rows)
    return hit


def notify(store, site_url: str, release: str, changes: dict[str, list[str]], names: dict[str, tuple[str, str]], log=print) -> int:
    """changes: facility_id -> lines describing what changed. names: facility_id -> (name, url_path).
    Sends one email per confirmed subscription whose hospital changed in this release."""
    if not enabled():
        return 0
    rows = store.read(TABLE)
    sent = 0
    for r in rows:
        if r["status"] != "confirmed" or r.get("last_sent_release") == release or r["facility_id"] not in changes:
            continue
        name, path = names.get(r["facility_id"], (r["facility_id"], "/"))
        es = r["lang"] == "es"
        pre = "/es" if es else ""
        body = "\n".join(changes[r["facility_id"]][:15])
        try:
            _send(r["email"], ("Resultados nuevos de CMS: " if es else "New CMS results: ") + name,
                  (f"CMS publicó resultados nuevos ({release}) para {name}:\n\n" if es else f"CMS published new results ({release}) for {name}:\n\n")
                  + body + f"\n\n{site_url}{pre}{path}#trends\n\n"
                  + ("Cancelar estas alertas: " if es else "Stop these alerts: ") + f"{site_url}/alerts/api/unsubscribe?t={r['unsub_token']}\n")
            r["last_sent_release"] = release
            sent += 1
        except Exception as e:  # one bad address never stops the rest
            log(f"alert to subscription {r['id']} failed: {type(e).__name__}")
    if sent:
        store.write(TABLE, rows)
    return sent


def release_changes(quality_api: dict, meta: dict) -> dict[str, list[str]]:
    """Lines like 'Overall star rating: 3 → 4' for measures whose value changed in the newest release."""
    out = {}
    for fid, d in quality_api.items():
        rels = d.get("releases") or []
        if len(rels) < 2:
            continue
        last = len(rels) - 1
        lines = []
        for m, entries in d.get("values", {}).items():
            if not entries or entries[-1][0] != last:
                continue
            new = entries[-1]
            prev = entries[-2] if len(entries) > 1 else None
            fmt = lambda e: (e[1] if e[1] is not None else ("" if e[2] is None else f"{e[2]:g}")) if e else "not published"
            if prev is None or fmt(prev) != fmt(new):
                lines.append(f"- {(meta.get(m) or {}).get('plain_name') or m}: {fmt(prev)} -> {fmt(new)}")
        if lines:
            out[fid] = lines
    return out
