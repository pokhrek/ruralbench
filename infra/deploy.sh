#!/usr/bin/env bash
# Build the image and deploy the import job and admin service.
# Usage: PROJECT=... ADMIN_EMAILS=a@x.com,b@y.com FIREBASE_API_KEY=... bash infra/deploy.sh
set -euo pipefail
: "${PROJECT:?}"; : "${ADMIN_EMAILS:?}"
REGION=${REGION:-us-central1}
BUCKET=${BUCKET:-$PROJECT-raw}
SITE_URL=${SITE_URL:-https://$PROJECT.web.app}
CONTACT=${CONTACT_EMAIL:-corrections@example.com}
VERSION=${VERSION:-$(date -u +%Y%m%d%H%M)}
IMAGE=$REGION-docker.pkg.dev/$PROJECT/rb/ruralbench:$VERSION
cd "$(dirname "$0")/.."
gcloud builds submit --project "$PROJECT" --region "$REGION" --tag "$IMAGE" --quiet .
ENVV="RB_PROJECT=$PROJECT,RB_REGION=$REGION,RB_BUCKET=$BUCKET,RB_HOSTING_SITE=$PROJECT,RB_SITE_URL=$SITE_URL,RB_CONTACT_EMAIL=$CONTACT,RB_APP_VERSION=$VERSION"
# Import job: one task, no retries, 30-minute timeout (COST-4, operating rules)
gcloud run jobs deploy rb-import --project "$PROJECT" --region "$REGION" --image "$IMAGE" --quiet \
  --service-account "rb-import@$PROJECT.iam.gserviceaccount.com" --tasks 1 --max-retries 0 --task-timeout 60m \
  --cpu 1 --memory 4Gi --command python --args=-m,rb.importer,--mode,refresh,--publish,firebase \
  --set-env-vars "$ENVV"
# Admin service: scale to zero, at most one instance (COST-4). Auth is enforced in the app (Firebase token + allowlist).
ENVFILE=$(mktemp)
cat > "$ENVFILE" <<YAML
RB_PROJECT: "$PROJECT"
RB_REGION: "$REGION"
RB_BUCKET: "$BUCKET"
RB_HOSTING_SITE: "$PROJECT"
RB_SITE_URL: "$SITE_URL"
RB_CONTACT_EMAIL: "$CONTACT"
RB_APP_VERSION: "$VERSION"
RB_ADMIN_ALLOWLIST: "$ADMIN_EMAILS"
RB_FIREBASE_API_KEY: "${FIREBASE_API_KEY:-}"
RB_FIREBASE_AUTH_DOMAIN: "$PROJECT.firebaseapp.com"
YAML
gcloud run deploy rb-admin --project "$PROJECT" --region "$REGION" --image "$IMAGE" --quiet \
  --service-account "rb-admin@$PROJECT.iam.gserviceaccount.com" --min-instances 0 --max-instances 1 \
  --cpu 1 --memory 512Mi --allow-unauthenticated --env-vars-file "$ENVFILE" \
  --set-secrets "RB_GEMINI_API_KEY=rb-gemini-key:latest"
rm -f "$ENVFILE"
# The admin service may start (with overrides) only the import job
gcloud run jobs add-iam-policy-binding rb-import --project "$PROJECT" --region "$REGION" --quiet \
  --member "serviceAccount:rb-admin@$PROJECT.iam.gserviceaccount.com" --role roles/run.developer >/dev/null
gcloud iam service-accounts add-iam-policy-binding "rb-import@$PROJECT.iam.gserviceaccount.com" --project "$PROJECT" --quiet \
  --member "serviceAccount:rb-admin@$PROJECT.iam.gserviceaccount.com" --role roles/iam.serviceAccountUser >/dev/null
# Hosting's /admin rewrite needs the publisher to read the admin service
gcloud run services add-iam-policy-binding rb-admin --project "$PROJECT" --region "$REGION" --quiet \
  --member "serviceAccount:rb-import@$PROJECT.iam.gserviceaccount.com" --role roles/run.viewer >/dev/null
echo "deployed $IMAGE"
