#!/usr/bin/env bash
# Monthly automatic refresh: 5th of each month, 7:00 US Central. Refresh mode skips unchanged datasets.
set -euo pipefail
: "${PROJECT:?}"; REGION=${REGION:-us-central1}
SA=rb-scheduler@$PROJECT.iam.gserviceaccount.com
gcloud services enable cloudscheduler.googleapis.com --project "$PROJECT" --quiet
gcloud iam service-accounts create rb-scheduler --display-name="RuralBench monthly refresh" --project "$PROJECT" 2>/dev/null || true
sleep 10
gcloud run jobs add-iam-policy-binding rb-import --project "$PROJECT" --region "$REGION" --quiet \
  --member "serviceAccount:$SA" --role roles/run.developer >/dev/null
gcloud iam service-accounts add-iam-policy-binding "rb-import@$PROJECT.iam.gserviceaccount.com" --project "$PROJECT" --quiet \
  --member "serviceAccount:$SA" --role roles/iam.serviceAccountUser >/dev/null
BODY='{"overrides":{"containerOverrides":[{"args":["-m","rb.importer","--mode","refresh","--publish","firebase","--trigger-type","scheduled","--triggered-by","cloud-scheduler"]}]}}'
URI="https://run.googleapis.com/v2/projects/$PROJECT/locations/$REGION/jobs/rb-import:run"
if gcloud scheduler jobs describe rb-monthly-refresh --location "$REGION" --project "$PROJECT" >/dev/null 2>&1; then CMD=update; else CMD=create; fi
gcloud scheduler jobs $CMD http rb-monthly-refresh --project "$PROJECT" --location "$REGION" --quiet \
  --schedule "0 7 5 * *" --time-zone "America/Chicago" --uri "$URI" --http-method POST \
  --headers "Content-Type=application/json" --message-body "$BODY" \
  --oauth-service-account-email "$SA" --oauth-token-scope "https://www.googleapis.com/auth/cloud-platform" \
  --attempt-deadline 60s --max-retry-attempts 0
echo "scheduler ok"
