# 3. Every file and why it is configured that way

## Python: `pyproject.toml` and `uv.lock`
- `dependencies` is only what the API needs. Training tools are in the `train` extra and test tools in the `dev` group,
  so they never reach the production image.
- `uv.lock` records the exact version and hash of every package. `uv sync --locked` fails if the two files disagree.

## `Dockerfile`
| Choice | Reason |
|---|---|
| Several stages | Build tools stay out of the final image |
| Dependencies copied before code | A code change reuses the cached dependency layer |
| `USER 10001` | A break-in does not start with root rights |
| `COPY build/model` | The model is part of the release |
| `.dockerignore` starts with `*` | Nothing enters the image unless allowed, so `.env` cannot leak in |

## `compose.yaml` (your laptop)
- All ports use `127.0.0.1`. MLflow has no login here, so it must not be exposed.
- `${HANDSET_API_KEY:?…}` stops with a message if the variable is missing, instead of running with an empty key.
- `read_only`, `cap_drop: [ALL]` and `no-new-privileges` remove rights the API does not need.
- `profiles: [jobs]` keeps `trainer` from starting with the services; you run it on demand.

| Service | Address |
|---|---|
| API documentation | http://127.0.0.1:18000/docs |
| MLflow | http://127.0.0.1:15000 |
| Prometheus | http://127.0.0.1:19091 |
| Grafana (user `admin`, password in `.env`) | http://127.0.0.1:13002 |

## `k8s/`
- `maxUnavailable: 0` starts a new pod before stopping an old one, so a release causes no gap.
- There is a memory limit but no CPU limit. Going over a memory limit kills the pod; a CPU limit only slows it, which
  would hurt response time.
- Egress is blocked completely. The model is in the image, so the API has nothing to call.
- `deploy.sh` generates the API key inside the cluster. It never touches git.

## `monitoring/`
- `alerts.yml` has four alerts. Each needs a human action; an alert nobody acts on trains people to ignore alerts.
- `alerts.test.yml` tests them with invented data.
- `for: 1m` means the condition must last one minute, which removes short spikes.
- Grafana reads its data source and dashboard from files, so a rebuilt Grafana is identical.

## `.github/workflows/ci.yml`
1. **quality:** formatting, lint, tests, alert tests.
2. **release:** train → gate → export → build → scan → deploy to a temporary cluster → smoke test → publish.

- `permissions: contents: read` is the default; only the release job may write packages.
- Actions, the scanner and `kind` are pinned by commit, digest or checksum.
- The image that is published is the same one that was scanned and tested. It is not rebuilt.

## Security summary
| Risk | Control |
|---|---|
| Anyone can call the API | API key, compared in constant time |
| Bad or hostile input | Strict types, ranges and no unknown fields |
| Model file that runs code | `skops` format instead of `pickle` |
| Vulnerable packages | Trivy blocks the release on fixable high or critical issues |
| Secrets in git | `.env` ignored, cluster secret generated in place |
| Personal data in logs | No IMEI or subscriber identity is accepted at all |
