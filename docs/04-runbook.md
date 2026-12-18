# 4. Runbook

For each alert: check, act, confirm. Commands assume Kubernetes; for Compose use `docker compose logs api`.

## ApiDown
1. `kubectl -n handset get pods` then `kubectl -n handset describe pod <name>`
2. `OOMKilled`: raise the memory limit. `CreateContainerConfigError`: the secret is missing, so run `k8s/deploy.sh`.
   `ImagePullBackOff`: wrong image name or no registry access.
3. If it began with a release: `kubectl -n handset rollout undo deployment/handset-api`
4. Confirm: `bash k8s/smoke-test.sh`

## HighErrorRate
1. `kubectl -n handset logs -l app=handset-api --tail=100`
2. Began with a release? Roll back first, investigate after.
3. 4xx answers are not counted: they mean the *caller* sent something wrong.

## SlowPredictions
1. `kubectl -n handset top pods` (needs metrics-server)
2. High traffic: `kubectl -n handset scale deployment/handset-api --replicas=4`
3. Normal traffic but slow: compare with the previous release.

## InputDrift
Drift is a question, not a verdict. **Do not retrain blindly.**
1. Which input? See the Grafana drift panel.
2. Is it a fault? A changed unit or a broken source upstream looks like drift. Fix the source, not the model.
3. Is it real? Retrain on recent data and let the gate decide:
   `handset train --drift --rows 40000 --seed 43`, then `handset promote`.
4. If the gate refuses, keep the champion. The old model can still be the better one; the walkthrough shows a case.
5. After a release, confirm PSI falls below 0.1. The new model carries a new reference.

## Roll back a model
| Situation | Command |
|---|---|
| Live in Kubernetes | `kubectl -n handset rollout undo deployment/handset-api` |
| In the registry, so the next build is right too | `handset rollback` |

Do both. The first fixes production now; the second stops the next build from shipping the bad model again.

## Rotate the API key
```bash
kubectl -n handset delete secret handset-api
bash k8s/deploy.sh
kubectl -n handset rollout restart deployment/handset-api
```
Callers need the new key at the same moment, because only one key is valid at a time.
