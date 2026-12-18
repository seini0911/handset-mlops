# Handset fraud scoring: an end-to-end MLOps project

Scores handset registrations (0 to 1) so that suspicious ones go to a human reviewer. The model is deliberately
simple. The point of the project is everything around it: **reproducible training, a model registry, an automatic
quality gate, secure delivery, monitoring and drift detection.**

> All data is synthetic. No real IMEI, person or operator data is used.

**Live demo:** https://digit--all.com:10443/docs (scoring needs an API key).

```
                 ┌────────── MLflow: tracking + registry ──────────┐
 synthetic ──►  train ──► challenger ──► quality gate ──► champion │
 data            ▲                        (or refused)       │     │
                 │                └──────────────────────────┼─────┘
        retrain on drift                                     ▼ export
                 │                        container image (API + model) ──► scan ──► Kubernetes
                 │                                                                    │
                 └──────── alerts ◄── Prometheus / Grafana ◄── /metrics ◄─────────────┘
```

## What it shows
| Skill | Where |
|---|---|
| CI/CD for ML | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| Model registry, versioned releases, rollback | [`registry.py`](src/handset/registry.py) |
| Containers and orchestration | [`Dockerfile`](Dockerfile), [`k8s/`](k8s) |
| Secure deployment | Non-root, read-only, API key, network policy, image scan, pinned dependencies |
| Monitoring and drift | [`drift.py`](src/handset/drift.py), [`monitoring/`](monitoring) |

## Results (synthetic test data)
| | Model | Simple rule |
|---|---|---|
| Cost per registration (lower is better) | **0.421** | 0.820 |
| Recall | 0.816 | |
| Precision | 0.268 | |
| Average precision | 0.553 | |

Low precision is a choice: we assume a missed fraud costs 10 times a needless review. See the
[model card](docs/model-card.md).

## Quick start
Needs Docker and [uv](https://docs.astral.sh/uv/) (`python -m pip install uv`).

```bash
uv sync --extra train
export MLFLOW_TRACKING_URI=sqlite:///mlflow.db   # PowerShell: $env:MLFLOW_TRACKING_URI="sqlite:///mlflow.db"
uv run handset train
uv run handset promote
uv run handset export
cp .env.example .env                             # then fill in both values
docker compose up -d --build api prometheus grafana
```
Open http://127.0.0.1:18000/docs.

## Guides
1. [Concepts](docs/01-concepts.md): every idea in plain words
2. [Walkthrough](docs/02-walkthrough.md): run it step by step, with expected output
3. [Configuration](docs/03-configuration.md): every file and why
4. [Runbook](docs/04-runbook.md): what to do when an alert fires
5. [Roadmap](docs/05-roadmap.md): how to learn it and extend it
6. [Server](docs/06-server.md): running it on a shared machine

## Known limits
The GitHub pipeline has not completed a run yet; so far its steps were run by hand on a laptop.

No true labels after release, no scheduled retraining, and no login on MLflow (local use only). Each pod measures
drift on its own traffic. The [roadmap](docs/05-roadmap.md) covers each one.
