"""Settings. Everything state- or deployment-specific comes from the environment
or from the seed files, never from code (design rule: configuration, not code)."""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from pathlib import Path

SEEDS = Path(__file__).resolve().parent.parent / "seeds"
APP_VERSION = os.environ.get("RB_APP_VERSION", "0.1.0")


@dataclass
class DatasetConfig:
    dataset_id: str
    title: str
    level: str  # hospital | state | national | reference
    kind: str  # normaliser name
    subject: str
    state_filter: bool
    required: bool
    enabled: bool
    expected_columns: list[str]
    source: str = "pdc"  # pdc = Provider Data Catalog; datajson = data.cms.gov catalog (latest year)
    source_title: str = ""
    state_column: str = "State"
    year_offset: int = 0  # datajson: 0 = latest data year, 1 = the year before, ...


@dataclass
class Settings:
    state: str = field(default_factory=lambda: os.environ.get("RB_STATE", "TX"))
    state_name: str = field(default_factory=lambda: os.environ.get("RB_STATE_NAME", "Texas"))
    site_name: str = field(default_factory=lambda: os.environ.get("RB_SITE_NAME", "RuralBench"))
    site_url: str = field(default_factory=lambda: os.environ.get("RB_SITE_URL", "https://ruralbench.web.app"))
    contact_email: str = field(default_factory=lambda: os.environ.get("RB_CONTACT_EMAIL", "corrections@example.com"))
    backend: str = field(default_factory=lambda: os.environ.get("RB_BACKEND", "local"))  # local | bigquery
    local_dir: Path = field(default_factory=lambda: Path(os.environ.get("RB_LOCAL_DIR", "./.rbdata")))
    project: str = field(default_factory=lambda: os.environ.get("RB_PROJECT", ""))
    region: str = field(default_factory=lambda: os.environ.get("RB_REGION", "us-central1"))
    bucket: str = field(default_factory=lambda: os.environ.get("RB_BUCKET", ""))
    hosting_site: str = field(default_factory=lambda: os.environ.get("RB_HOSTING_SITE", ""))
    import_job: str = field(default_factory=lambda: os.environ.get("RB_IMPORT_JOB", "rb-import"))
    source_base: str = field(default_factory=lambda: os.environ.get(
        "RB_SOURCE_BASE", "https://data.cms.gov/provider-data/api/1"))
    user_agent: str = field(default_factory=lambda: os.environ.get(
        "RB_USER_AGENT", "RuralBench data loader (+https://ruralbench.web.app/about/)"))
    row_change_tolerance: float = float(os.environ.get("RB_ROW_TOLERANCE", "0.20"))
    lock_minutes: int = int(os.environ.get("RB_LOCK_MINUTES", "30"))
    max_bytes_billed: int = int(os.environ.get("RB_MAX_BYTES_BILLED", str(1024**3)))  # COST-3
    admin_allowlist: list[str] = field(default_factory=lambda: [
        e.strip().lower() for e in os.environ.get("RB_ADMIN_ALLOWLIST", "").split(",") if e.strip()])


def load_dataset_config(path: Path | None = None) -> list[DatasetConfig]:
    path = path or SEEDS / "dataset_config.csv"
    out = []
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out.append(DatasetConfig(
                dataset_id=r["dataset_id"], title=r["title"], level=r["level"], kind=r["kind"],
                subject=r["subject"], state_filter=r["state_filter"] == "1",
                required=r["required"] == "1", enabled=r["enabled"] == "1",
                expected_columns=[c for c in r["expected_columns"].split("|") if c],
                source=r.get("source") or "pdc", source_title=r.get("source_title") or "",
                state_column=r.get("state_column") or "State", year_offset=int(r.get("year_offset") or 0)))
    return out


def load_measure_dim_seed(path: Path | None = None) -> dict[str, dict]:
    path = path or SEEDS / "measure_dim.csv"
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["measure_id"]: r for r in csv.DictReader(fh)}
