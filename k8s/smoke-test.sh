#!/usr/bin/env bash
# Prove the deployed API scores a request and refuses one without a key.
set -euo pipefail

key="$(kubectl -n handset get secret handset-api -o jsonpath='{.data.api-key}' | base64 -d)"
kubectl -n handset port-forward service/handset-api 18001:80 >/dev/null &
forward=$!
trap 'kill $forward 2>/dev/null || true' EXIT
for _ in $(seq 20); do curl -sf localhost:18001/healthz >/dev/null && break; sleep 1; done

body='{"price_ratio":0.3,"days_since_import":5,"sim_swaps_30d":5,"subscribers_30d":2,"imei_seen_count":3,"luhn_valid":false,"tac_known":false,"importer_flagged":true,"channel":"informal"}'
post() { curl -s -H 'Content-Type: application/json' -d "$body" "$@" localhost:18001/predict; }

answer="$(post -H "X-API-Key: $key")"
echo "with key:    $answer"
grep -q '"decision":"review"' <<<"$answer"

status="$(post -o /dev/null -w '%{http_code}')"
echo "without key: HTTP $status"
[ "$status" = 401 ]
echo "smoke test passed"
