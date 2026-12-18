# 2. Walkthrough

Do this once, slowly, with the code open. All outputs below are real results from this project.

**You need:** Docker Desktop, Python 3.12 or 3.13, and Git Bash. Close other containers first: on a busy 14 GB laptop,
training took over 3 minutes instead of seconds.

## Step 0: install
```bash
python -m pip install uv
uv sync --extra train
cp .env.example .env
```
Put a long random value after each `=` in `.env`. `openssl rand -hex 24` makes one.
**Learn:** `uv.lock` gives everyone the same versions.

## Step 1: test
```bash
uv run pytest
```
**Expect:** `22 passed`. **Read:** `tests/test_registry.py`. The tests describe what the system promises.

## Step 2: start the registry
```bash
docker compose build mlflow
docker compose up -d mlflow
```
Open http://127.0.0.1:15000. It is empty for now.

In Git Bash, run `export MSYS_NO_PATHCONV=1` once, or Windows rewrites paths such as `/build/model`.

## Step 3: train
```bash
docker compose run --rm trainer handset train
```
```
registered handset-fraud v1 as challenger (logistic_regression, threshold 0.09)
  test average_precision: 0.553
  test precision: 0.268
  test recall: 0.816
  test cost: 0.421
  test cost of the simple rule: 0.820
```
**What happened:** data was generated and validated, two algorithms were trained, the cheaper one on validation data
won, and it was judged once on test data. It is registered but **not live**.
**Look:** in MLflow, open the run and compare its two child runs.
**Notice:** Windows and Linux gave identical numbers. That is reproducibility.

## Step 4: pass the quality gate
```bash
docker compose run --rm trainer handset promote
```
```
challenger v1: cost 0.421, recall 0.816
GATE PASSED: v1 is now champion
```

## Step 5: build and run the API
```bash
docker compose run --rm trainer handset export --to /build/model
docker compose up -d --build api prometheus grafana
```
Open http://127.0.0.1:18000/docs, choose `/predict`, and enter your key in the `x-api-key` field. Try it without the
key too: you get 401.

## Step 6: watch normal traffic
```bash
set -a; . ./.env; set +a
uv run handset simulate --count 400
```
Open Grafana at http://127.0.0.1:13002 (user `admin`). Every drift value stays near 0.03 or below.

## Step 7: let the world change
```bash
uv run handset simulate --count 1000 --drift
```
After about a minute, http://127.0.0.1:19091/alerts shows three `InputDrift` alerts:

| Input | PSI before | PSI after |
|---|---|---|
| price_ratio | 0.02 | **0.50** |
| sim_swaps_30d | 0.03 | **0.37** |
| channel | 0.01 | **0.29** |
| luhn_valid (did not change) | 0.00 | 0.00 |

## Step 8: retrain, and be refused
```bash
docker compose run --rm trainer handset train --drift --seed 43
docker compose run --rm trainer handset promote
```
```
challenger v2: cost 0.498, recall 0.963
champion   v1: cost 0.474, recall 0.981
GATE FAILED: cost 0.498 is worse than champion 0.474
```
**The most important lesson here.** Inputs drifted, yet the old model is still better, because the link between inputs
and fraud did not change. Automatic retraining without a gate would have made production worse.

## Step 9: retrain with more data
```bash
docker compose run --rm trainer handset train --drift --seed 43 --rows 40000
docker compose run --rm trainer handset promote
```
```
challenger v3: cost 0.444, recall 0.975
champion   v1: cost 0.453, recall 0.985
GATE PASSED: v3 is now champion
```
**Be honest about this:** the gap is small and could be chance. Real teams add confidence intervals.

## Step 10: roll back, then forward
```bash
docker compose run --rm trainer handset rollback   # champion: v3 -> v1
docker compose run --rm trainer handset rollback   # champion: v1 -> v3
```
No file moved. Only a label did.

## Step 11: release the new model
Repeat step 5, then step 7. With v3 the same changed traffic gives a PSI below 0.02: the new model was trained on the
new market, so it is no longer a surprise.

**But look at the decisions:** 318 of 400 go to review. No team can review 80% of registrations. Statistically fine is
not the same as useful: here you would go back to the business about the 10:1 cost assumption or review capacity.

## Step 12: Kubernetes
Install [kind](https://kind.sigs.k8s.io), which runs a cluster inside Docker. Stop Compose first to free memory.
```bash
docker compose stop
kind create cluster --name handset
kind load docker-image handset-api:local --name handset
bash k8s/deploy.sh
bash k8s/smoke-test.sh
```
```
with key:    {"score":0.9973,"decision":"review","threshold":0.1,...}
without key: HTTP 401
smoke test passed
```
Practise a release and a rollback:
```bash
kubectl -n handset set env deployment/handset-api RELEASE=2
kubectl -n handset rollout status deployment/handset-api
kubectl -n handset rollout undo deployment/handset-api
kubectl -n handset get pods
```
Kill a pod with `kubectl -n handset delete pod <name>` and watch Kubernetes replace it.

## Step 13: clean up
```bash
kind delete cluster --name handset
docker compose down        # add -v to delete the MLflow history as well
```
