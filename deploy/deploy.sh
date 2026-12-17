#!/usr/bin/env bash
# Deploy Cielo to real Google Cloud. WRITTEN, NOT RUN: it needs a Google Cloud account
# with billing, which this project does not use. Every command is a standard gcloud call.
set -euo pipefail
PROJECT="${PROJECT:?set PROJECT}"; REGION="${REGION:-southamerica-west1}"   # Santiago region
gcloud config set project "$PROJECT"
gcloud services enable run.googleapis.com cloudscheduler.googleapis.com pubsub.googleapis.com \
  firestore.googleapis.com artifactregistry.googleapis.com
gcloud firestore databases create --location="$REGION"
gcloud artifacts repositories create cielo --repository-format=docker --location="$REGION"
IMAGE="$REGION-docker.pkg.dev/$PROJECT/cielo/cielo:$(git rev-parse --short HEAD)"
gcloud builds submit --tag "$IMAGE" .
gcloud iam service-accounts create cielo-run
gcloud iam service-accounts create cielo-invoker
SA_RUN="cielo-run@$PROJECT.iam.gserviceaccount.com"; SA_INV="cielo-invoker@$PROJECT.iam.gserviceaccount.com"
gcloud projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$SA_RUN" --role=roles/datastore.user
gcloud projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$SA_RUN" --role=roles/pubsub.publisher
gcloud run deploy cielo --image "$IMAGE" --region "$REGION" --service-account "$SA_RUN" \
  --no-allow-unauthenticated --memory 512Mi --set-env-vars FORECAST_TOPIC=forecast-ready
URL="$(gcloud run services describe cielo --region "$REGION" --format='value(status.url)')"
gcloud run services add-iam-policy-binding cielo --region "$REGION" \
  --member="serviceAccount:$SA_INV" --role=roles/run.invoker
gcloud pubsub topics create forecast-ready
gcloud pubsub subscriptions create forecast-ready-push --topic forecast-ready \
  --push-endpoint="$URL/pubsub/push" --push-auth-service-account="$SA_INV"
# Every morning after the night is over, like the local stand-in in tools/scheduler.py.
gcloud scheduler jobs create http cielo-nightly-refresh --location "$REGION" \
  --schedule "0 8 * * *" --time-zone "America/Santiago" --http-method POST \
  --uri "$URL/tasks/refresh" --oidc-service-account-email "$SA_INV"
