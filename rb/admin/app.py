"""Admin service (Cloud Run rb-admin). Serves /admin and its API.

Every API call requires a Firebase ID token for a verified Google account on the
allowlist (RB_ADMIN_ALLOWLIST); anything else gets 403 (SEC-4). The service can read
operations and reporting tables, write run rows and start the import job. It never
writes hospital data."""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from jinja2 import Environment, FileSystemLoader, select_autoescape

from rb.common.config import Settings, load_dataset_config
from rb.common.store import get_store, now_utc
from rb.importer.run import MODES

settings = Settings()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
_tpl = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"), autoescape=select_autoescape())
FREE_STORAGE = 10 * 1024**3
FREE_QUERY = 1024**4
_usage_cache: dict = {}

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' https://www.gstatic.com https://apis.google.com; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data: https://*.googleusercontent.com; "
        "connect-src 'self' https://*.googleapis.com; frame-src https://*.firebaseapp.com https://accounts.google.com; "
        "frame-ancestors 'none'"),
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow",
    "Cache-Control": "no-store",
}


@app.middleware("http")
async def headers(request: Request, call_next):
    resp = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        resp.headers[k] = v
    return resp


def store():
    return get_store(settings)


def verify_token(token: str) -> dict:
    """Separate function so tests can replace it."""
    from google.auth.transport import requests as greq
    from google.oauth2 import id_token
    return id_token.verify_firebase_token(token, greq.Request(), audience=settings.project)


def require_admin(authorization: str = Header(default="")) -> str:
    if not authorization.startswith("Bearer "):
        raise HTTPException(403, "Sign-in required")
    try:
        claims = app.state.verify(authorization[7:])
    except Exception:
        raise HTTPException(403, "Invalid sign-in token")
    email = (claims.get("email") or "").lower()
    if not claims.get("email_verified") or email not in settings.admin_allowlist:
        raise HTTPException(403, "This account is not allowed")
    return email


app.state.verify = verify_token


@app.get("/admin", response_class=HTMLResponse)
@app.get("/admin/", response_class=HTMLResponse)
def admin_page():
    cfg = {"apiKey": os.environ.get("RB_FIREBASE_API_KEY", ""),
           "authDomain": os.environ.get("RB_FIREBASE_AUTH_DOMAIN", f"{settings.project}.firebaseapp.com"),
           "projectId": settings.project}
    return _tpl.get_template("admin.html").render(cfg=cfg, site=settings)


@app.get("/admin/static/admin.js")
def admin_js():
    from fastapi.responses import FileResponse
    return FileResponse(Path(__file__).parent / "templates" / "admin.js", media_type="text/javascript")


def _latest_runs(limit=50):
    runs = store().read("ops.load_run")
    runs.sort(key=lambda r: r.get("started_at") or "", reverse=True)
    return runs[:limit]


@app.get("/admin/api/status")
def status(_: str = Depends(require_admin)):
    st = store()
    last = (st.read("mart.last_load") or [{}])[0]
    runs = _latest_runs(1)
    checks = [r for r in _latest_runs(200) if r.get("status") in ("success", "no change", "partial")]
    return {"last_load": last, "latest_run": runs[0] if runs else None,
            "last_checked": checks[0]["started_at"] if checks else None,
            "needs_review": st.read("mart.needs_review"),
            "schema_changes": [r for r in st.read("ops.load_dataset")
                               if r.get("schema_changes") and runs and r["run_id"] == runs[0]["run_id"]]}


@app.get("/admin/api/sources")
def sources(_: str = Depends(require_admin)):
    from rb.importer.source import Source
    src = Source(settings)
    last = {}
    for r in store().read("ops.load_dataset"):
        if r.get("status") == "loaded" and (r.get("finished_at") or "") >= (last.get(r["dataset_id"], {}).get("finished_at") or ""):
            last[r["dataset_id"]] = r
    latest_any = {}
    for r in store().read("ops.load_dataset"):
        if (r.get("finished_at") or "") >= (latest_any.get(r["dataset_id"], {}).get("finished_at") or ""):
            latest_any[r["dataset_id"]] = r
    out = []
    for c in load_dataset_config():
        row = {"dataset_id": c.dataset_id, "title": c.title, "required": c.required, "enabled": c.enabled}
        prev = last.get(c.dataset_id, {})
        row.update(loaded_modified=prev.get("source_modified"), state_rows=prev.get("rows_state"),
                   last_result=(latest_any.get(c.dataset_id) or {}).get("status"))
        if not c.enabled:
            row["state"] = "disabled"
        else:
            try:
                m = src.metadata_for(c)
                row["source_modified"] = m.modified
                row["state"] = ("never loaded" if not prev else
                                "up to date" if prev.get("source_modified") == m.modified else "new data available")
            except Exception as e:
                row["state"] = f"source error: {e}"[:120]
        out.append(row)
    return out


@app.get("/admin/api/runs")
def runs(_: str = Depends(require_admin)):
    return _latest_runs(50)


@app.get("/admin/api/runs/{run_id}")
def run_detail(run_id: str, _: str = Depends(require_admin)):
    run = next((r for r in store().read("ops.load_run") if r["run_id"] == run_id), None)
    if not run:
        raise HTTPException(404, "Run not found")
    return {"run": run, "datasets": [r for r in store().read("ops.load_dataset") if r["run_id"] == run_id]}


def start_job(run_id: str, mode: str, email: str, force_override: bool) -> None:
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    args = ["-m", "rb.importer", "--mode", mode, "--run-id", run_id, "--trigger-type", "manual",
            "--triggered-by", email, "--publish", "firebase"]
    if force_override:
        args.append("--allow-row-change")
    url = (f"https://run.googleapis.com/v2/projects/{settings.project}/locations/{settings.region}"
           f"/jobs/{settings.import_job}:run")
    r = AuthorizedSession(creds).post(url, json={"overrides": {"containerOverrides": [{"args": args}]}})
    if r.status_code >= 300:
        raise RuntimeError(f"Could not start the import job: {r.status_code} {r.text[:300]}")


@app.post("/admin/api/runs")
async def create_run(request: Request, email: str = Depends(require_admin)):
    body = await request.json()
    mode = body.get("mode", "refresh")
    if mode not in MODES:
        raise HTTPException(400, f"mode must be one of {MODES}")
    st = store()
    all_runs = st.read("ops.load_run")
    now = datetime.now(timezone.utc)
    for r in all_runs:
        if r.get("status") in ("running", "queued"):
            started = datetime.fromisoformat(str(r["started_at"]).replace("Z", "+00:00"))
            if now - started < timedelta(minutes=settings.lock_minutes):
                return JSONResponse({"error": f"A run is already in progress (started {r['started_at']}). "
                                              "Wait for it to finish."}, status_code=409)  # ADM-6
    run_id = now.strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:6]
    row = {"run_id": run_id, "trigger_type": "manual", "triggered_by": email, "mode": mode, "status": "queued",
           "current_step": "Starting the import job", "started_at": now_utc(), "app_version": None, "message": ""}
    st.write("ops.load_run", all_runs + [row])
    try:
        app.state.start_job(run_id, mode, email, bool(body.get("override_row_check")))
    except Exception as e:
        row.update(status="failed", message=str(e)[:500], finished_at=now_utc())
        st.write("ops.load_run", all_runs + [row])
        raise HTTPException(502, str(e)[:300])
    return {"run_id": run_id}  # ADM-1: returns at once


app.state.start_job = start_job


@app.get("/admin/api/usage")
def usage(_: str = Depends(require_admin)):
    now = datetime.now(timezone.utc)
    if _usage_cache.get("at") and now - _usage_cache["at"] < timedelta(minutes=10):
        return _usage_cache["data"]
    u = store().usage()
    data = {**u, "storage_limit": FREE_STORAGE, "query_limit": FREE_QUERY,
            "storage_pct": round(100 * u["storage_bytes"] / FREE_STORAGE, 2),
            "query_pct": round(100 * u["query_bytes_month"] / FREE_QUERY, 2)}
    _usage_cache.update(at=now, data=data)
    return data


@app.get("/admin/api/costs")
def costs(_: str = Depends(require_admin)):
    """Budget guardrails and what the free-tier services are doing. Billing status is read live when allowed."""
    billing = {"enabled": None}
    try:
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        creds, _p = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        r = AuthorizedSession(creds).get(f"https://cloudbilling.googleapis.com/v1/projects/{settings.project}/billingInfo",
                                         timeout=10)
        if r.ok:
            billing = {"enabled": r.json().get("billingEnabled", False)}
    except Exception:
        pass
    from rb import qa as qamod
    qa = _qa
    return {"budget_usd": float(os.environ.get("RB_BUDGET_USD", "10")), "cutoff": "Billing is unlinked automatically at 100%",
            "alerts": [50, 90, 100], "billing": billing, "project": settings.project, "site_url": settings.site_url,
            "qa": {"enabled": bool(os.environ.get("RB_GEMINI_API_KEY")), "today": qa.day_count if qa else 0,
                   "daily_cap": qamod.DAILY_CAP,
                   "per_visitor_hour": qamod.PER_IP_HOUR, "model": qamod.MODEL, "tier": "Gemini API free tier (unbilled project)"},
            "free_tier": [
                {"service": "Firebase Hosting", "limit": "10 GB storage, 360 MB/day transfer"},
                {"service": "Cloud Run (job + admin)", "limit": "180,000 vCPU-seconds, 2 million requests a month"},
                {"service": "BigQuery", "limit": "10 GB storage, 1 TiB queries a month (capped at 20 GiB/day)"},
                {"service": "Cloud Storage", "limit": "5 GB in us-central1"},
                {"service": "Cloud Scheduler", "limit": "3 jobs"},
                {"service": "Secret Manager", "limit": "6 secret versions, 10,000 reads a month"}]}


# ---- public plain-English questions (served at /ask/api through Hosting)
from pydantic import BaseModel  # noqa: E402

from rb.qa import QA, clean_question  # noqa: E402

_qa: QA | None = None


class Question(BaseModel):
    q: str = ""
    lang: str = "en"


def get_qa() -> QA:
    global _qa
    if _qa is None:
        _qa = QA(settings.site_url, os.environ.get("RB_GEMINI_API_KEY", ""))
    return _qa


@app.post("/ask/api")
@app.post("/ask/api/")
def ask_api(body: Question, request: Request, x_forwarded_for: str = Header(default="")):
    es = body.lang == "es"
    q = clean_question(body.q)
    if len(q) < 4:
        raise HTTPException(400, "Escriba una pregunta." if es else "Please type a question.")
    qa = get_qa()
    if not qa.api_key:
        raise HTTPException(503, "Las preguntas no están disponibles." if es else "Questions are not available right now.")
    ip = (x_forwarded_for.split(",")[0].strip() or (request.client.host if request.client else "")) or "unknown"
    why = qa.allow(ip)
    if why == "daily":
        raise HTTPException(429, "Se alcanzó el límite diario de preguntas. Vuelva mañana." if es else
                            "Today's free question limit has been reached. Please try again tomorrow.")
    if why == "visitor":
        raise HTTPException(429, "Demasiadas preguntas en una hora. Espere un poco." if es else
                            "Too many questions in an hour. Please wait a little.")
    try:
        answer = qa.ask(q)
    except Exception:
        raise HTTPException(502, "No se pudo responder ahora. Intente más tarde." if es else
                            "The answer service is busy. Please try again later.")
    from rb.qa import build_table
    try:
        table = build_table(qa, q, body.lang)
    except Exception:
        table = None
    return JSONResponse({"answer": answer or ("Sin respuesta." if es else "No answer."), "table": table})


# ---- email alerts (off until RB_ALERTS_ENABLED=1 and SMTP settings exist)
from rb import alerts  # noqa: E402


class AlertReq(BaseModel):
    email: str = ""
    facility_id: str = ""
    lang: str = "en"


@app.post("/alerts/api/subscribe")
def alerts_subscribe(body: AlertReq, request: Request, x_forwarded_for: str = Header(default="")):
    es = body.lang == "es"
    if not alerts.enabled():
        raise HTTPException(503, "Las alertas no están disponibles." if es else "Alerts are not available yet.")
    ip = (x_forwarded_for.split(",")[0].strip() or (request.client.host if request.client else "")) or "unknown"
    if get_qa().allow("alert:" + ip):
        raise HTTPException(429, "Demasiadas solicitudes. Intente más tarde." if es else "Too many requests. Please try later.")
    store = get_store(settings)
    h = next((x for x in store.read("mart.hospital_summary") if x["facility_id"] == body.facility_id), None)
    if not h:
        raise HTTPException(400, "Hospital desconocido." if es else "Unknown hospital.")
    try:
        res = alerts.subscribe(store, settings.site_url.rstrip("/"), body.email, body.facility_id, h["name"].title(), body.lang)
    except Exception:
        raise HTTPException(502, "No se pudo enviar el correo." if es else "Could not send the email. Please try later.")
    if res == "invalid":
        raise HTTPException(400, "Revise el correo." if es else "Please check the email address.")
    if res == "limit":
        raise HTTPException(400, "Límite de hospitales alcanzado." if es else "You already follow the most hospitals allowed.")
    return {"ok": True, "message": "Revise su correo para confirmar." if es else "Check your email to confirm."}


def _page(msg):
    return HTMLResponse(f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                        f"<title>{settings.site_name}</title><body style='font-family:system-ui;max-width:600px;margin:40px auto;padding:0 16px'>"
                        f"<h1>{settings.site_name}</h1><p>{msg}</p><p><a href='/'>Home</a></p>")


@app.get("/alerts/api/confirm")
def alerts_confirm(t: str = ""):
    ok = alerts.confirm(get_store(settings), t)
    return _page("Your alerts are on. We will email you when CMS publishes new results." if ok else "This link has expired or was already used.")


@app.get("/alerts/api/unsubscribe")
def alerts_unsub(t: str = ""):
    ok = alerts.unsubscribe(get_store(settings), t)
    return _page("You will not get any more alerts, and your address has been erased." if ok else "This link has expired or was already used.")


@app.get("/healthz")
def health():
    return {"ok": True}
