"""The import and refresh routine (build plan: "Import and refresh routine").

Run as:  python -m rb.importer --mode refresh|check|force|publish
The same code runs on a laptop (RB_BACKEND=local) and as the Cloud Run job."""
from __future__ import annotations

import gzip
import json
import time
import traceback
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from rb.common.config import APP_VERSION, DatasetConfig, Settings, load_dataset_config
from rb.common.parse import row_hash
from rb.common.store import Store, now_utc
from rb.importer.normalize import KEYS, check_schema, normalize, read_csv_filtered
from rb.importer.source import Source, sha256

CORE_TABLES = list(KEYS)
MODES = ("check", "refresh", "force", "publish", "history")


class RunRefused(Exception):
    pass


@dataclass
class DatasetOutcome:
    cfg: DatasetConfig
    audit: dict
    tables: dict[str, list[dict]] = field(default_factory=dict)
    failed: bool = False
    skipped: bool = False


def _parse_ts(v: str | None) -> datetime | None:
    if not v:
        return None
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))


class Runner:
    def __init__(self, settings: Settings, store: Store, source: Source, *, publisher=None,
                 log=print):
        self.s = settings
        self.store = store
        self.source = source
        self.publisher = publisher
        self.log = log
        self.configs = [c for c in load_dataset_config()]

    # ---------- audit helpers ----------
    def _runs(self) -> list[dict]:
        return self.store.read("ops.load_run")

    def _save_run(self, run: dict) -> None:
        runs = [r for r in self._runs() if r["run_id"] != run["run_id"]]
        runs.append(run)
        runs.sort(key=lambda r: r.get("started_at") or "")
        self.store.write("ops.load_run", runs)

    def _step(self, run: dict, step: str) -> None:
        self.log(f"[{run['run_id']}] {step}")
        run["current_step"] = step
        self._save_run(run)

    def last_success_by_dataset(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for r in self.store.read("ops.load_dataset"):
            if r.get("status") == "loaded":
                prev = out.get(r["dataset_id"])
                if not prev or (r.get("finished_at") or "") > (prev.get("finished_at") or ""):
                    out[r["dataset_id"]] = r
        return out

    def _write_audits(self, outcomes: list[DatasetOutcome]) -> None:
        if not outcomes:
            return
        mine = {(o.audit["run_id"], o.audit["dataset_id"]) for o in outcomes}
        rest = [r for r in self.store.read("ops.load_dataset") if (r["run_id"], r["dataset_id"]) not in mine]
        self.store.write("ops.load_dataset", rest + [o.audit for o in outcomes])

    # ---------- lock ----------
    def _lock(self, run_id: str) -> None:
        runs = self._runs()
        now = datetime.now(timezone.utc)
        changed = False
        for r in runs:
            if r["run_id"] == run_id or r.get("status") not in ("running", "queued"):
                continue
            started = _parse_ts(r.get("started_at")) or now
            if now - started < timedelta(minutes=self.s.lock_minutes):
                raise RunRefused(f"Run {r['run_id']} has been running since {r.get('started_at')}")
            r["status"] = "failed"
            r["message"] = "Marked failed: exceeded the run lock time"
            r["finished_at"] = now_utc()
            changed = True
        if changed:
            self.store.write("ops.load_run", runs)

    # ---------- main ----------
    def run(self, mode: str = "refresh", *, run_id: str | None = None, trigger_type: str = "command line",
            triggered_by: str = "", allow_row_change: bool = False) -> dict:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:6]
        self._lock(run_id)
        t0 = time.time()
        existing = next((r for r in self._runs() if r["run_id"] == run_id), {})
        run = {
            **{k: None for k in ("finished_at", "duration_seconds", "source_release_date", "site_published_at")},
            "run_id": run_id, "trigger_type": existing.get("trigger_type") or trigger_type,
            "triggered_by": existing.get("triggered_by") or triggered_by, "mode": mode,
            "status": "running", "current_step": "Starting", "started_at": existing.get("started_at") or now_utc(),
            "datasets_total": 0, "datasets_loaded": 0, "datasets_skipped": 0, "datasets_failed": 0,
            "rows_inserted": 0, "rows_updated": 0, "rows_deleted": 0, "marts_rebuilt": False,
            "site_published": False, "pages_rendered": 0, "app_version": APP_VERSION, "message": "",
        }
        self._save_run(run)
        outcomes: list[DatasetOutcome] = []
        try:
            if mode == "history":
                from rb.importer.history import load_history
                self._step(run, "Loading archived quarterly releases")
                n = load_history(self.store, self.s, self.source, log=lambda m: self.log(f"[{run_id}] {m}"))
                from rb.importer.supplemental import load_supplemental
                self._step(run, "Loading clinician, nursing home and home health files")
                load_supplemental(self.store, self.s, self.source, log=lambda m: self.log(f"[{run_id}] {m}"))
                self._rebuild_and_publish(run)
                run["status"] = "success"
                run["message"] = f"Loaded {n} archived quarterly releases and rebuilt the site"
            elif mode == "publish":
                self._rebuild_and_publish(run)
                run["status"] = "success"
                run["message"] = "Rebuilt reporting tables and site from current data"
            else:
                outcomes = self._load(run, mode, allow_row_change)
        except RunRefused:
            raise
        except Exception as e:  # never leave a run open
            run["status"] = "failed"
            run["message"] = f"{type(e).__name__}: {e}"[:900]
            self.log(traceback.format_exc())
        finally:
            run["finished_at"] = now_utc()
            run["duration_seconds"] = round(time.time() - t0, 1)
            run["current_step"] = "Finished"
            self._write_audits(outcomes)
            self._save_run(run)
        self.log(f"[{run_id}] {run['status']}: {run['message']}")
        return run

    def _load(self, run: dict, mode: str, allow_row_change: bool) -> list[DatasetOutcome]:
        enabled = [c for c in self.configs if c.enabled]
        run["datasets_total"] = len(enabled)
        last = self.last_success_by_dataset()
        outcomes: list[DatasetOutcome] = []

        for cfg in enabled:
            self._step(run, f"Reading {cfg.title}")
            audit = {k: None for k in (
                "source_modified", "source_released", "source_url", "file_bytes", "file_sha256", "gcs_uri",
                "rows_in_file", "rows_state", "schema_changes", "error_message")}
            audit.update({"run_id": run["run_id"], "dataset_id": cfg.dataset_id, "title": cfg.title,
                          "status": "pending", "rows_inserted": 0, "rows_updated": 0, "rows_deleted": 0,
                          "rows_unchanged": 0, "started_at": now_utc(), "finished_at": None})
            o = DatasetOutcome(cfg, audit)
            outcomes.append(o)
            try:
                meta = self.source.metadata_for(cfg)
                audit.update(source_modified=meta.modified, source_released=meta.released,
                             source_url=meta.download_url)
                if cfg.source == "datajson":
                    audit["title"] = meta.title  # includes the data year
                prev = last.get(cfg.dataset_id)
                if mode in ("refresh", "check") and prev and prev.get("source_modified") == meta.modified:
                    o.skipped = True
                    audit["status"] = "skipped"
                    audit["rows_state"] = prev.get("rows_state")
                    continue
                if mode == "check":
                    audit["status"] = "new data available" if prev else "never loaded"
                    continue
                data = self.source.download(meta)
                digest = sha256(data)
                audit.update(file_bytes=len(data), file_sha256=digest)
                if mode == "refresh" and prev and prev.get("file_sha256") == digest:
                    o.skipped = True
                    audit["status"] = "skipped"
                    audit["rows_state"] = prev.get("rows_state")
                    continue
                audit["gcs_uri"] = self.store.put_raw(
                    f"raw/{cfg.dataset_id}/{meta.modified}/{cfg.dataset_id}.csv.gz", gzip.compress(data))
                header, n_rows, state_rows = read_csv_filtered(data, cfg, self.s.state)
                del data
                missing, added = check_schema(cfg, header)
                if added or missing:
                    audit["schema_changes"] = json.dumps({"missing": missing, "added": added})
                key_cols = {"Facility ID", "Measure ID", "HCAHPS Measure ID", "State", "Footnote", "Provider CCN",
                            "Rndrng_Prvdr_CCN", "DRG_Cd", cfg.state_column}
                if [m for m in missing if m in key_cols]:
                    raise ValueError(f"Missing key columns: {missing}")
                audit["rows_in_file"] = n_rows
                audit["rows_state"] = len(state_rows)
                # validation
                if not n_rows or not state_rows:
                    raise ValueError("File or state selection has no rows")
                if prev and prev.get("rows_state") and not allow_row_change:
                    change = abs(len(state_rows) - prev["rows_state"]) / prev["rows_state"]
                    if change > self.s.row_change_tolerance:
                        raise ValueError(f"State row count changed {change:.0%} since the last load "
                                         f"({prev['rows_state']} -> {len(state_rows)})")
                o.tables = normalize(cfg, state_rows, self.s.state)
                for table, trows in o.tables.items():
                    keys = KEYS[table]
                    dup = [k for k, n in Counter(tuple(r[c] for c in keys) for r in trows).items() if n > 1]
                    if dup:
                        raise ValueError(f"{len(dup)} duplicate keys in {table}, e.g. {dup[0]}")
                audit["status"] = "staged"
            except Exception as e:
                o.failed = True
                audit["status"] = "failed"
                audit["error_message"] = f"{type(e).__name__}: {e}"[:900]
                self.log(f"  {cfg.dataset_id} failed: {e}")
            finally:
                audit["finished_at"] = now_utc()

        run["datasets_skipped"] = sum(o.skipped for o in outcomes)
        run["datasets_failed"] = sum(o.failed for o in outcomes)
        if mode == "check":
            run["status"] = "no change"
            changed = [o.cfg.title for o in outcomes if not o.skipped]
            run["message"] = (f"{len(changed)} datasets have new data" if changed else "Source unchanged")
            for o in outcomes:
                if o.audit["status"] == "pending":
                    o.audit["status"] = "skipped"
            return outcomes
        failed_required = [o for o in outcomes if o.failed and o.cfg.required]
        if failed_required:
            run["status"] = "failed"
            run["message"] = (f"{failed_required[0].cfg.title}: {failed_required[0].audit['error_message']}. "
                              "The live site was not changed.")[:900]
            return outcomes
        staged = [o for o in outcomes if o.audit["status"] == "staged"]
        if not staged:
            run["status"] = "no change"
            run["message"] = "Source unchanged since the last load"
            return outcomes

        self._step(run, "Counting changes and merging")
        self._merge(run, staged)
        run["datasets_loaded"] = len(staged)
        self._write_audits(outcomes)
        releases = [o.audit["source_released"] for o in outcomes if o.audit.get("source_released")]
        run["source_release_date"] = max(releases) if releases else None
        self._rebuild_and_publish(run)
        run["status"] = "partial" if any(o.failed for o in outcomes) else "success"
        run["message"] = (f"Loaded {len(staged)} datasets: {run['rows_inserted']} inserted, "
                          f"{run['rows_updated']} updated, {run['rows_deleted']} deleted")
        return outcomes

    def _merge(self, run: dict, staged: list[DatasetOutcome]) -> None:
        """Keyed merge: unchanged rows keep their stamps, changed rows are updated,
        new keys are inserted, and keys gone from this dataset are deleted."""
        ts = now_utc()
        new_tables: dict[str, list[dict]] = {}
        for table in CORE_TABLES:
            touching = [o for o in staged if table in o.tables]
            if not touching:
                continue
            keys = KEYS[table]
            current = self.store.read(f"core.{table}")
            # Tables fed by several datasets are split by source_dataset; deletes stay inside a dataset.
            ids = {o.cfg.dataset_id for o in touching}
            multi = table in ("measure_result", "benchmark", "finance_history", "inpatient_history", "drg_history", "outpatient_history")
            keep = [r for r in current if multi and r.get("source_dataset") not in ids]
            cur_by_key = {tuple(r.get(c) for c in keys): r for r in current
                          if not multi or r.get("source_dataset") in ids}
            out = list(keep)
            for o in touching:
                ins = upd = same = 0
                seen = set()
                for r in o.tables[table]:
                    k = tuple(r[c] for c in keys)
                    seen.add(k)
                    h = row_hash(r)
                    old = cur_by_key.get(k)
                    if old and old.get("row_hash") == h:
                        out.append({**r, "row_hash": h, "last_changed_run_id": old.get("last_changed_run_id"),
                                    "last_changed_at": old.get("last_changed_at")})
                        same += 1
                    else:
                        out.append({**r, "row_hash": h, "last_changed_run_id": run["run_id"],
                                    "last_changed_at": ts})
                        upd += bool(old)
                        ins += not old
                mine = [k for k, r in cur_by_key.items()
                        if (not multi or r.get("source_dataset") == o.cfg.dataset_id)]
                dele = sum(1 for k in mine if k not in seen)
                a = o.audit
                a["rows_inserted"] += ins
                a["rows_updated"] += upd
                a["rows_unchanged"] += same
                a["rows_deleted"] += dele
                run["rows_inserted"] += ins
                run["rows_updated"] += upd
                run["rows_deleted"] += dele
            new_tables[table] = out
        # write core tables, then history (one partition per dataset and release)
        if "hospital" in new_tables:
            new_ids = {r["facility_id"] for r in new_tables["hospital"]}
            gone = [r for r in self.store.read("core.hospital") if r["facility_id"] not in new_ids]
            if gone:
                release = next((o.audit.get("source_released") for o in staged
                                if o.cfg.kind == "hospital_info"), None) or ts[:10]
                removed = self.store.read("ops.removed_hospital") + [
                    {"facility_id": r["facility_id"], "name": r["name"], "slug": r["slug"],
                     "city": r.get("city"), "removed_run_id": run["run_id"], "removed_release": release}
                    for r in gone]
                self.store.write("ops.removed_hospital", removed)
        for table, rows in new_tables.items():
            self.store.write(f"core.{table}", rows)
        for o in staged:
            release = o.audit.get("source_released") or o.audit.get("source_modified") or ts[:10]
            rows = [dict(r, _table=t) for t, rs in o.tables.items() for r in rs]
            self.store.write_history(o.cfg.dataset_id, release, rows)
            o.audit["status"] = "loaded"

    def _rebuild_and_publish(self, run: dict) -> None:
        from rb.marts.build import build_marts
        from rb.site.render import render_site

        self._step(run, "Rebuilding reporting tables")
        marts = build_marts(self.store, self.s, run)
        run["marts_rebuilt"] = True
        self._step(run, "Rendering pages")
        site = render_site(marts, self.s)
        run["pages_rendered"] = site.page_count
        if self.publisher is not None:
            self._step(run, "Publishing site")
            self.publisher.publish(site)
            run["site_published"] = True
            run["site_published_at"] = now_utc()
        try:  # email alerts (a no-op unless enabled)
            from rb import alerts
            if alerts.enabled() and run.get("mode") in ("refresh", "force"):
                ch = alerts.release_changes(marts.get("quality_api", {}), marts.get("history_meta", {}))
                names = {h["facility_id"]: (h["name"].title(), h["url_path"]) for h in marts["hospital_summary"]}
                n = alerts.notify(self.store, self.s.site_url.rstrip("/"), (marts.get("releases") or ["?"])[-1], ch, names,
                                  log=lambda m: self.log(m))
                self._step(run, f"Sent {n} alert emails")
        except Exception as e:
            self._step(run, f"Alert emails skipped: {type(e).__name__}")
        # last_load is written after publishing so the stamp matches the live site
        self.store.write("mart.last_load", [marts["last_load"]])
