# RuralBench

Texas hospital pages from Medicare's public data: CMS Provider Data Catalog → BigQuery → static HTML on Firebase Hosting, with an admin page on Cloud Run.

## Live resources (project `ruralbench-tx-2612`, us-central1)

| Piece | Where |
|---|---|
| Import job | Cloud Run job `rb-import` (1 task, no retries, 30 min timeout) |
| Admin service | Cloud Run service `rb-admin` (0–1 instances) |
| Warehouse | BigQuery `rb_raw` (7-day expiry), `rb_core`, `rb_hist` (per-dataset, partitioned by release), `rb_mart`, `rb_ops` |
| Raw files | `gs://ruralbench-tx-2612-raw` (deleted after 400 days) |
| Site | Firebase Hosting site `ruralbench-tx-2612` |
| Cost guardrails | $10 budget (alerts 50/90/100%), billing cutoff function, BigQuery 20 GiB/day query quota, max bytes billed 1 GB per query |

## Run locally

```
pip install -r requirements.txt pytest httpx
python -m rb.importer --mode refresh --publish local --out ./public   # downloads from CMS
python -m http.server -d public 8000
python -m pytest -q tests
```

`RB_BACKEND=local` (default) keeps tables in `./.rbdata`. `--source-dir DIR` reads CSVs and `meta_<id>.json` from a folder instead of CMS.

Modes: `check` (report changes only), `refresh` (load changed datasets, rebuild, publish), `force` (reload all; add `--allow-row-change` to accept >20% row swings), `publish` (rebuild and publish from current data).

## Runbook

- **Refresh:** admin page → Load and refresh. Or `gcloud run jobs execute rb-import --region us-central1`.
- **Roll back the site:** Firebase console → Hosting → release history → Rollback.
- **Add a dataset:** add a row to `rb/seeds/dataset_config.csv` with a `kind` the normaliser knows, rebuild and deploy.
- **Show a new measure:** add it to `rb/seeds/measure_dim.csv` (unseeded measures are hidden and listed under Needs review).
- **Add a state:** set `RB_STATE` / `RB_STATE_NAME` on the job; everything else is configuration.
- **Deploy code:** `PROJECT=ruralbench-tx-2612 ADMIN_EMAILS=you@gmail.com FIREBASE_API_KEY=... bash infra/deploy.sh`
- **First-time setup:** `infra/setup.sh`; billing cutoff function in `infra/billing_cutoff/`.

## Design notes

- Writes use BigQuery batch load jobs (free); reads use `tabledata.list` (free). The keyed merge and change counts run in Python on the ~90,000 Texas rows, which keeps query usage near zero.
- A failed required dataset stops the run before any table is written; the live site is untouched.
- The whole site is released as one Hosting version.
