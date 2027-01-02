#!/usr/bin/env bash
# frontend と backend を、1つの Cloud Run サービスとしてデプロイする。
# 使い方と、初回だけ要る準備は deployments/README.md を参照。
set -euo pipefail

# 無ければここで止まる
: "${PROJECT:?プロジェクト ID を指定してください}"
: "${PROJECT_NUMBER:?プロジェクト番号を指定してください}"
: "${ORCHESTRATOR_ID:?orchestrator の Runtime の ID を指定してください}"
REGION=asia-northeast1
SERVICE=a2a-okaki

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TAG="$(date +%Y%m%d-%H%M%S)"
IMAGE_PREFIX="${REGION}-docker.pkg.dev/${PROJECT}/app/${SERVICE}"
ORCHESTRATOR_URL="https://${REGION}-aiplatform.googleapis.com/v1beta1/projects/${PROJECT_NUMBER}/locations/${REGION}/reasoningEngines/${ORCHESTRATOR_ID}/a2a"

for name in backend frontend; do
  echo "==> ${name} をビルド"
  gcloud builds submit "${ROOT}/${name}" \
    --project "${PROJECT}" \
    --service-account "projects/${PROJECT}/serviceAccounts/image-builder@${PROJECT}.iam.gserviceaccount.com" \
    --gcs-source-staging-dir "gs://build-source-${PROJECT}/source" \
    --config "${ROOT}/deployments/cloudbuild.yaml" \
    --substitutions "_IMAGE=${IMAGE_PREFIX}-${name}:${TAG}"
done

echo "==> Cloud Run にデプロイ"
# - IAP を有効にし、許可した人だけが開けるようにする（画面と API にログイン機能が無いため）
# - 外からの通信を受けるのは、--port を付けた frontend だけ
# - timeout は、backend が orchestrator を待つ上限（Agent Card の読み込み30秒 + 質問200秒）より長くする
gcloud run deploy "${SERVICE}" \
  --project "${PROJECT}" \
  --region "${REGION}" \
  --service-account "${SERVICE}@${PROJECT}.iam.gserviceaccount.com" \
  --no-allow-unauthenticated \
  --iap \
  --timeout 240 \
  --min-instances 0 \
  --max-instances 2 \
  --container frontend \
  --image "${IMAGE_PREFIX}-frontend:${TAG}" \
  --port 8080 \
  --cpu 1 --memory 256Mi \
  --depends-on backend \
  --container backend \
  --image "${IMAGE_PREFIX}-backend:${TAG}" \
  --cpu 1 --memory 512Mi \
  --set-env-vars "ORCHESTRATOR_URL=${ORCHESTRATOR_URL},LOG_LEVEL=INFO" \
  --startup-probe tcpSocket.port=8081,periodSeconds=2,failureThreshold=30
