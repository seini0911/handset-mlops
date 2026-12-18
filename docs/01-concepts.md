# 1. Concepts

Read this first. Each idea has a plain explanation, then where to see it in this project.

## The problem MLOps solves

Normal software changes when its **code** changes. A machine-learning system changes when its **code, data or
model** changes. It can also become wrong while nothing changes, because the world moved. MLOps is the set of
habits that keeps such a system reproducible, safe to release and watched.

## The life of a model

```
 data ──► train ──► registry ──► quality gate ──► image ──► cluster ──► monitoring
  ▲                (challenger)   (champion)                                │
  └──────────────────────── retrain when inputs drift ◄─────────────────────┘
```

## Data and training

| Concept | Meaning | Where |
|---|---|---|
| **Feature** | An input of the model, such as the number of SIM swaps | `FEATURES` in `data.py` |
| **Label / target** | What we predict: fraud, 1 or 0 | `TARGET` in `data.py` |
| **Train / validation / test** | Learn on train, make choices on validation, judge once on test. Choosing on the test set makes results look better than they are | `split()` |
| **Data validation** | Refuse bad data before training, instead of quietly training a bad model | `validate()` |
| **Reproducibility** | Same inputs give the same result. Here: fixed seed, locked dependencies, logged parameters and a data fingerprint | `fingerprint()`, `uv.lock` |
| **Training/serving skew** | The model sees differently prepared data in production than in training. Avoided by keeping preprocessing inside the model and using one `prepare()` function | `candidates()`, `prepare()` |
| **Class imbalance** | Fraud is rare, so a model that always says "no fraud" has high accuracy and no value. That is why accuracy is not used here | `evaluate()` |

## Measuring a model

- **Recall:** of all real frauds, the share we caught.
- **Precision:** of everything we flagged, the share that was really fraud.
- **Threshold:** the score above which we flag. Lower it and recall rises while precision falls.
- **Average precision:** quality across all thresholds. Suits rare events. A random model scores about the fraud rate.
- **Cost:** what the business feels. We assume a missed fraud costs 10 and a needless review costs 1, and choose the
  threshold with the lowest total. *The 10:1 ratio is an assumption. In a real project, the business decides it.*
- **Baseline:** a simple rule with no ML. If the model cannot beat it, do not ship the model.

## Tracking and registry

- **Experiment tracking:** every training run records its parameters, metrics and files, so you can answer "what
  exactly produced this model?" months later.
- **Model registry:** a numbered catalogue of models. Version 3 never changes.
- **Alias:** a movable label on a version. We use `challenger` (new, unproven), `champion` (approved) and `previous`
  (for rollback). Promotion moves a label; it does not copy or rebuild a model.
- **Quality gate:** automatic checks a challenger must pass to become champion.

## Delivery

- **CI (continuous integration):** every change is tested automatically.
- **CD (continuous delivery):** every change that passes becomes a release that is ready to deploy.
- **Container image:** the application and everything it needs, frozen together.
- **Immutable release:** the model is *baked into* the image. One image is one exact code + model pair, so a rollback
  restores both together and the API needs no registry to start.
- **Digest:** the fingerprint of an image. A tag like `v1` can be moved to other content; a digest cannot.

## Kubernetes

| Object | Its job |
|---|---|
| **Pod** | One running copy of the API |
| **Deployment** | Keeps 2 pods alive and replaces them gradually on a release |
| **Service** | One stable address in front of the changing pods |
| **Secret** | Holds the API key, outside the code |
| **Startup / readiness / liveness probe** | Has it started? / Send it traffic? / Restart it? |
| **PodDisruptionBudget** | Keeps one pod running during planned maintenance |
| **NetworkPolicy** | A firewall for pods |
| **Pod Security "restricted"** | The cluster refuses pods that run as root |

## Monitoring

A model needs two kinds of monitoring:

1. **Service health**, like any API: traffic, errors, speed.
2. **Model health:** are the inputs still like the training data, and are the decisions still sensible?

**Data drift** means the inputs changed. **Concept drift** means the link between inputs and fraud changed.
We measure data drift with **PSI** (Population Stability Index): split values into bins and compare the share in each
bin, live against training. Rule of thumb: below 0.1 is stable, above 0.2 needs investigation.

**What drift does not tell you:** whether the model is now wrong. For that you need the true labels, which arrive
later, for example after a customs investigation. This project does not simulate that delay (see the roadmap).
