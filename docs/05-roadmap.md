# 5. Learning roadmap

What exists is a complete small system. This is how to make it yours, then grow it. Hours are rough; tick a box only
when you can explain the step without reading.

## Stage 1: understand
- [ ] Run every command in [the walkthrough](02-walkthrough.md) yourself.
- [ ] Explain the diagram in [concepts](01-concepts.md) aloud in English, then in French.
- [ ] Break it on purpose: set `MIN_RECALL = 0.99` in `registry.py` and watch the gate refuse. Put it back.
- [ ] Change `COST_MISSED_FRAUD` to 3 and predict what happens to recall before you run it.

## Stage 2: change it yourself (week 1 to 2)
- [ ] Add a feature, such as `warranty_claims`, through data, API and tests.
- [ ] Add a third candidate, such as a random forest.
- [ ] Add an alert for "share sent to review doubled" with its own test.
- [ ] Add a pull request and let CI refuse a failing test.

## Stage 3: production gaps (week 3 to 6)
| Gap today | Learn | Build |
|---|---|---|
| Training runs by command | Airflow or Argo Workflows | Scheduled retraining that stops at the gate |
| MLflow uses SQLite, no login | PostgreSQL, S3 storage, SSO | A shared tracking server |
| Deployment is a script | Helm, Argo CD (GitOps) | Git is the only way to change the cluster |
| Each pod measures its own drift | Event logging, batch jobs | One drift calculation over all traffic |
| No true labels | Delayed feedback | Live precision and recall |
| All traffic moves at once | Canary and shadow releases | 10% of traffic to the new model first |
| One shared API key | OAuth2 / OIDC, rate limits | A key per client |

## Stage 4: cloud and certification (month 2 to 4)
- [ ] Terraform: create a small cluster and destroy it again the same day.
- [ ] One cloud. AWS is the most requested; SageMaker shows how a managed platform does these same steps.
- [ ] A certificate that employers recognise: CKA or CKAD for Kubernetes, or an AWS machine-learning certificate.

## Stage 5: second project
An LLM service with document search (RAG), automatic evaluation, and cost and latency dashboards.
