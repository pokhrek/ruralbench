#!/usr/bin/env bash
# One-time Google Cloud setup for RuralBench. Safe to re-run (each step tolerates "already exists").
# Usage: PROJECT=ruralbench-tx-2612 ADMIN_EMAILS=you@gmail.com bash infra/setup.sh
set -uo pipefail
: "${PROJECT:?set PROJECT}"; : "${ADMIN_EMAILS:?set ADMIN_EMAILS}"
REGION=${REGION:-us-central1}
BUCKET=${BUCKET:-$PROJECT-raw}
IMPORT_SA=rb-import@$PROJECT.iam.gserviceaccount.com
ADMIN_SA=rb-admin@$PROJECT.iam.gserviceaccount.com
g() { gcloud "$@" --project "$PROJECT" --quiet; }

echo "== APIs"
g services enable bigquery.googleapis.com storage.googleapis.com run.googleapis.com artifactregistry.googleapis.com \
  cloudbuild.googleapis.com firebase.googleapis.com firebasehosting.googleapis.com identitytoolkit.googleapis.com iam.googleapis.com

echo "== BigQuery datasets (US)"
for ds in rb_core rb_hist rb_mart rb_ops; do bq --project_id="$PROJECT" mk -f --location=US -d "$ds" 2>/dev/null || true; done
# Staging tables expire after 7 days (COST-6)
bq --project_id="$PROJECT" mk -f --location=US --default_table_expiration 604800 -d rb_raw 2>/dev/null || true

echo "== Raw file bucket (Standard, us-central1, delete after 400 days: COST-5)"
gcloud storage buckets create "gs://$BUCKET" --project "$PROJECT" --location="$REGION" --default-storage-class=STANDARD \
  --uniform-bucket-level-access 2>/dev/null || true
cat > /tmp/rb-lifecycle.json <<'JSON'
{"rule":[{"action":{"type":"Delete"},"condition":{"age":400}}]}
JSON
gcloud storage buckets update "gs://$BUCKET" --lifecycle-file=/tmp/rb-lifecycle.json --project "$PROJECT"

echo "== Service accounts (SEC-2)"
g iam service-accounts create rb-import --display-name="RuralBench import job" 2>/dev/null || true
g iam service-accounts create rb-admin --display-name="RuralBench admin service" 2>/dev/null || true
sleep 10
bind() { g projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$1" --role="$2" --condition=None >/dev/null; }
# import job: writes all datasets, runs load jobs, writes raw files, publishes Hosting
bind "$IMPORT_SA" roles/bigquery.dataEditor
bind "$IMPORT_SA" roles/bigquery.jobUser
bind "$IMPORT_SA" roles/firebasehosting.admin
bind "$IMPORT_SA" roles/serviceusage.serviceUsageConsumer
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$IMPORT_SA" \
  --role=roles/storage.objectAdmin --project "$PROJECT" >/dev/null
# admin service: reads reporting/ops, writes run rows only, starts the job, reads usage
bind "$ADMIN_SA" roles/bigquery.jobUser
bind "$ADMIN_SA" roles/bigquery.metadataViewer
bind "$ADMIN_SA" roles/bigquery.resourceViewer
for ds in rb_mart; do
  bq --project_id="$PROJECT" show --format=prettyjson "$ds" >/dev/null
done
python3 - "$PROJECT" "$ADMIN_SA" <<'PY'
# dataset-level grants: viewer on rb_mart, editor on rb_ops (run rows); nothing on rb_core/rb_hist/rb_raw
import sys
from google.cloud import bigquery
p, sa = sys.argv[1], sys.argv[2]
c = bigquery.Client(project=p)
for ds, role in (("rb_mart", "READER"), ("rb_ops", "WRITER")):
    d = c.get_dataset(f"{p}.{ds}")
    entries = list(d.access_entries)
    if not any(e.entity_id == sa for e in entries):
        entries.append(bigquery.AccessEntry(role, "userByEmail", sa))
        d.access_entries = entries
        c.update_dataset(d, ["access_entries"])
print("dataset grants ok")
PY

echo "== Artifact Registry (keep the two newest images: COST-7)"
g artifacts repositories create rb --repository-format=docker --location="$REGION" 2>/dev/null || true
cat > /tmp/rb-cleanup.json <<'JSON'
[{"name":"keep-2","action":{"type":"Keep"},"mostRecentVersions":{"keepCount":2}},
 {"name":"delete-rest","action":{"type":"Delete"},"condition":{"tagState":"ANY"}}]
JSON
g artifacts repositories set-cleanup-policies rb --location="$REGION" --policy=/tmp/rb-cleanup.json --no-dry-run >/dev/null
echo "setup done"
