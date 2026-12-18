"""Storage backends.

LocalStore keeps every table as a JSON-lines file, for laptop runs and tests.
BigQueryStore keeps the same tables in BigQuery and the raw files in Cloud Storage.

Cost notes for BigQueryStore (free-tier design):
- Writes use batch load jobs, which are free. No streaming inserts (no free allowance).
- Reads use tabledata.list (list_rows), which is free; no query bytes are billed.
- History is written by truncating one release partition, so a repeat load is harmless.
- The only queries are the usage meter, each capped by maximum_bytes_billed (COST-3).
"""
from __future__ import annotations

import gzip
import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from rb.common.config import Settings

DATASETS = {"raw": "rb_raw", "core": "rb_core", "hist": "rb_hist", "mart": "rb_mart", "ops": "rb_ops"}

# Fixed schemas for the operations tables (so empty tables still have columns).
OPS_SCHEMAS: dict[str, dict[str, str]] = {
    "ops.load_run": {
        "run_id": "STRING", "trigger_type": "STRING", "triggered_by": "STRING", "mode": "STRING",
        "status": "STRING", "current_step": "STRING", "started_at": "TIMESTAMP", "finished_at": "TIMESTAMP",
        "duration_seconds": "FLOAT64", "datasets_total": "INT64", "datasets_loaded": "INT64",
        "datasets_skipped": "INT64", "datasets_failed": "INT64", "rows_inserted": "INT64",
        "rows_updated": "INT64", "rows_deleted": "INT64", "source_release_date": "DATE",
        "marts_rebuilt": "BOOL", "site_published": "BOOL", "site_published_at": "TIMESTAMP",
        "pages_rendered": "INT64", "app_version": "STRING", "message": "STRING",
    },
    "ops.load_dataset": {
        "run_id": "STRING", "dataset_id": "STRING", "title": "STRING", "status": "STRING",
        "source_modified": "DATE", "source_released": "DATE", "source_url": "STRING",
        "file_bytes": "INT64", "file_sha256": "STRING", "gcs_uri": "STRING", "rows_in_file": "INT64",
        "rows_state": "INT64", "rows_inserted": "INT64", "rows_updated": "INT64", "rows_deleted": "INT64",
        "rows_unchanged": "INT64", "schema_changes": "STRING", "started_at": "TIMESTAMP",
        "finished_at": "TIMESTAMP", "error_message": "STRING",
    },
}


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _infer_schema(rows: list[dict]) -> dict[str, str]:
    types: dict[str, str] = {}
    for r in rows:
        for k, v in r.items():
            if v is None:
                types.setdefault(k, "")
                continue
            t = ("BOOL" if isinstance(v, bool) else "FLOAT64" if isinstance(v, (int, float))
                 else "STRING")
            if types.get(k) in ("", None):
                types[k] = t
            elif types[k] != t:
                types[k] = "STRING"
    return {k: (t or "STRING") for k, t in types.items()}


class Store:
    def read(self, table: str) -> list[dict]: ...
    def write(self, table: str, rows: list[dict]) -> None: ...
    def write_history(self, dataset_id: str, release: str, rows: list[dict]) -> None: ...
    def put_raw(self, path: str, data: bytes) -> str: ...
    def usage(self) -> dict: ...
    def exists(self, table: str) -> bool: ...


class LocalStore(Store):
    def __init__(self, settings: Settings):
        self.root = Path(settings.local_dir)
        self.root.mkdir(parents=True, exist_ok=True)

    def _p(self, table: str) -> Path:
        layer, name = table.split(".", 1)
        p = self.root / DATASETS[layer] / f"{name}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def exists(self, table: str) -> bool:
        return self._p(table).exists()

    def read(self, table: str) -> list[dict]:
        p = self._p(table)
        if not p.exists():
            return []
        with open(p, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]

    def write(self, table: str, rows: list[dict]) -> None:
        p = self._p(table)
        tmp = p.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, default=str) + "\n")
        tmp.replace(p)

    def write_history(self, dataset_id: str, release: str, rows: list[dict]) -> None:
        p = self.root / "rb_hist" / dataset_id.replace("-", "_") / f"{release}.jsonl.gz"
        p.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(p, "wt", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps({**r, "release_date": release}, default=str) + "\n")

    def put_raw(self, path: str, data: bytes) -> str:
        p = self.root / "raw_files" / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return str(p)

    def usage(self) -> dict:
        size = sum(f.stat().st_size for f in self.root.rglob("*") if f.is_file())
        return {"storage_bytes": size, "query_bytes_month": 0, "backend": "local"}


class BigQueryStore(Store):
    def __init__(self, settings: Settings):
        from google.cloud import bigquery, storage  # imported lazily for laptop use
        self.bq_mod = bigquery
        self.s = settings
        self.bq = bigquery.Client(project=settings.project)
        self.gcs = storage.Client(project=settings.project) if settings.bucket else None

    def _id(self, table: str) -> str:
        layer, name = table.split(".", 1)
        return f"{self.s.project}.{DATASETS[layer]}.{name}"

    def exists(self, table: str) -> bool:
        from google.api_core.exceptions import NotFound
        try:
            self.bq.get_table(self._id(table))
            return True
        except NotFound:
            return False

    def read(self, table: str) -> list[dict]:
        from google.api_core.exceptions import NotFound
        try:
            t = self.bq.get_table(self._id(table))
        except NotFound:
            return []
        out = []
        for row in self.bq.list_rows(t):  # free: tabledata.list
            d = {}
            for k, v in row.items():
                if isinstance(v, datetime):
                    v = v.isoformat()
                elif isinstance(v, date):
                    v = v.isoformat()
                d[k] = v
            out.append(d)
        return out

    def _schema(self, table: str, rows: list[dict]):
        bq = self.bq_mod
        declared = OPS_SCHEMAS.get(table)
        if declared is None:
            declared = _infer_schema(rows)
        return [bq.SchemaField(k, t) for k, t in declared.items()]

    def _load(self, table_id: str, rows: list[dict], schema, partition_field: str | None = None):
        bq = self.bq_mod
        cfg = bq.LoadJobConfig(
            schema=schema,
            write_disposition=bq.WriteDisposition.WRITE_TRUNCATE,
            source_format=bq.SourceFormat.NEWLINE_DELIMITED_JSON,
            ignore_unknown_values=False,
        )
        if partition_field:
            cfg.time_partitioning = bq.TimePartitioning(field=partition_field,
                                                        expiration_ms=5 * 366 * 86400 * 1000)  # COST-6
            # a new column in a later release is added to the history table, not rejected
            cfg.schema_update_options = [bq.SchemaUpdateOption.ALLOW_FIELD_ADDITION]
        clean = [{k: v for k, v in r.items() if v is not None} for r in rows]
        self.bq.load_table_from_json(clean, table_id, job_config=cfg).result()

    def write(self, table: str, rows: list[dict]) -> None:
        self._load(self._id(table), rows, self._schema(table, rows))

    def write_history(self, dataset_id: str, release: str, rows: list[dict]) -> None:
        name = dataset_id.replace("-", "_")
        rows = [{**r, "release_date": release} for r in rows]
        schema = self._schema("hist." + name, rows)
        schema = [f if f.name != "release_date" else self.bq_mod.SchemaField("release_date", "DATE")
                  for f in schema]
        # Partition decorator: replaces only this release's partition.
        target = f"{self.s.project}.rb_hist.{name}${release.replace('-', '')}"
        self._load(target, rows, schema, partition_field="release_date")

    def put_raw(self, path: str, data: bytes) -> str:
        if not self.gcs:
            return ""
        blob = self.gcs.bucket(self.s.bucket).blob(path)
        blob.upload_from_string(data, content_type="application/gzip")
        return f"gs://{self.s.bucket}/{path}"

    def query(self, sql: str) -> list[dict]:
        cfg = self.bq_mod.QueryJobConfig(maximum_bytes_billed=self.s.max_bytes_billed)
        return [dict(r.items()) for r in self.bq.query(sql, job_config=cfg).result()]

    def usage(self) -> dict:
        storage = 0
        for ds in DATASETS.values():
            try:
                for t in self.bq.list_tables(f"{self.s.project}.{ds}"):
                    storage += self.bq.get_table(t).num_bytes or 0
            except Exception:
                pass
        qbytes = 0
        try:
            r = self.query(
                f"SELECT IFNULL(SUM(total_bytes_billed),0) AS b FROM "
                f"`{self.s.project}`.`region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT "
                f"WHERE creation_time >= TIMESTAMP_TRUNC(CURRENT_TIMESTAMP(), MONTH)")
            qbytes = int(r[0]["b"])
        except Exception:
            pass
        return {"storage_bytes": storage, "query_bytes_month": qbytes, "backend": "bigquery"}


def get_store(settings: Settings) -> Store:
    return BigQueryStore(settings) if settings.backend == "bigquery" else LocalStore(settings)
