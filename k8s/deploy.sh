#!/usr/bin/env bash
# Deploy to the current kubectl context.
set -euo pipefail
cd "$(dirname "$0")"

kubectl apply -f namespace.yaml
# Create the secret once. It is generated here and never written to a file or to git.
if ! kubectl -n handset get secret handset-api >/dev/null 2>&1; then
  kubectl -n handset create secret generic handset-api --from-literal=api-key="$(openssl rand -hex 24)"
fi
kubectl apply -k .
kubectl -n handset rollout status deployment/handset-api --timeout=180s
