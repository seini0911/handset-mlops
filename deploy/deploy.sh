#!/usr/bin/env bash
# Run on the server: deploy/deploy.sh <image>
# Releases an image that CI has already tested. If it fails, the previous one is put back.
set -euo pipefail
cd "$(dirname "$0")"

image=${1:?usage: deploy.sh ghcr.io/OWNER/REPO/api:TAG}
set -a; . ./.env; set +a
previous=$(cat .current-image 2>/dev/null || true)

# Shared server: never be the project that fills the disk.
free_gb=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
if (( free_gb < 15 )); then echo "only ${free_gb} GB free, refusing" >&2; exit 1; fi

release() { HANDSET_IMAGE=$1 docker compose up -d --wait --wait-timeout 300; }

check() {
  local url="https://$SITE_HOST:$SITE_PORT" body code
  local curl=(curl -sS --max-time 20 --retry 5 --retry-delay 3 --retry-connrefused
    --resolve "$SITE_HOST:$SITE_PORT:127.0.0.1")
  body='{"price_ratio":0.2,"days_since_import":3,"sim_swaps_30d":4,"subscribers_30d":5,"imei_seen_count":3,"luhn_valid":false,"tac_known":false,"importer_flagged":true,"channel":"informal"}'
  code=$("${curl[@]}" -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d "$body" "$url/predict")
  [[ $code == 401 ]] || { echo "expected 401 without a key, got $code" >&2; return 1; }
  code=$("${curl[@]}" -o /dev/null -w '%{http_code}' "$url/metrics")
  [[ $code == 404 ]] || { echo "/metrics must not be public, got $code" >&2; return 1; }
  # The key goes through a file descriptor, so it never shows in the process list.
  "${curl[@]}" --fail -H @<(echo "X-API-Key: $HANDSET_API_KEY") -H 'Content-Type: application/json' -d "$body" "$url/predict" || return 1
  echo
}

# An image loaded with "docker load" is already here and has no registry to pull from.
docker image inspect "$image" >/dev/null 2>&1 || docker pull -q "$image"
if release "$image" && check; then
  [[ -z $previous || $image == "$previous" ]] || echo "$previous" > .previous-image
  echo "$image" > .current-image
  echo "released $image"
else
  echo "release failed" >&2
  if [[ -n $previous ]]; then echo "restoring $previous" >&2; release "$previous"; fi
  exit 1
fi
