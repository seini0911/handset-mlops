"""Train candidates, pick one, log everything to MLflow and register it as 'challenger'."""

import mlflow
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from handset import data
from handset.drift import build_reference

EXPERIMENT = "handset-fraud"
MODEL_NAME = "handset-fraud"
# Business assumption: a missed fraud costs 10 times a needless manual review.
COST_MISSED_FRAUD = 10
COST_FALSE_ALARM = 1
# skops refuses to load types it cannot prove safe. A malicious file could abuse this one. We accept
# it, and nothing else, because only this pipeline writes the files it loads.
TRUSTED_TYPES = ["sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor"]


def candidates(seed: int) -> dict[str, Pipeline]:
    def pipeline(estimator) -> Pipeline:
        # Preprocessing lives inside the model, so training and serving cannot disagree.
        prep = ColumnTransformer(
            [
                ("num", StandardScaler(), data.NUMERIC),
                ("bin", "passthrough", data.BINARY),
                (
                    "cat",
                    OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                    data.CATEGORICAL,
                ),
            ]
        )
        return Pipeline([("prep", prep), ("model", estimator)])

    return {
        "logistic_regression": pipeline(LogisticRegression(max_iter=1000)),
        "gradient_boosting": pipeline(
            HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, random_state=seed)
        ),
    }


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """The one place that fixes column order and types for training and serving."""
    return df[data.FEATURES].astype(
        {**dict.fromkeys(data.NUMERIC, "float64"), **dict.fromkeys(data.BINARY, "int64")}
    )


def cost(y, flagged) -> float:
    """Average cost per registration."""
    y, flagged = np.asarray(y), np.asarray(flagged)
    missed = ((y == 1) & ~flagged).sum()
    false_alarms = ((y == 0) & flagged).sum()
    return float(missed * COST_MISSED_FRAUD + false_alarms * COST_FALSE_ALARM) / len(y)


def best_threshold(y, scores) -> float:
    grid = np.linspace(0.02, 0.90, 89)
    return round(float(grid[np.argmin([cost(y, scores >= t) for t in grid])]), 2)


def evaluate(model, threshold: float, df: pd.DataFrame) -> dict[str, float]:
    y = df[data.TARGET]
    scores = model.predict_proba(prepare(df))[:, 1]
    flagged = scores >= threshold
    return {
        "average_precision": float(average_precision_score(y, scores)),
        "roc_auc": float(roc_auc_score(y, scores)),
        "precision": float(precision_score(y, flagged, zero_division=0)),
        "recall": float(recall_score(y, flagged)),
        "cost": cost(y, flagged),
    }


def rule_cost(df: pd.DataFrame) -> float:
    """Baseline without ML: flag a bad checksum, an unknown model or a flagged importer."""
    return cost(
        df[data.TARGET],
        (~df["luhn_valid"] | ~df["tac_known"] | df["importer_flagged"]).to_numpy(),
    )


def train(rows: int, seed: int, drift: bool) -> str:
    """Return the registered model version."""
    df = data.generate(rows, seed, drift)
    data.validate(df)
    train_df, val_df, test_df = data.split(df, seed)

    mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run() as parent:
        # promote() rebuilds the same test set from these parameters.
        mlflow.log_params({"rows": rows, "seed": seed, "drift": drift})
        mlflow.set_tag("data_fingerprint", data.fingerprint(df))

        results = {}
        for name, model in candidates(seed).items():
            with mlflow.start_run(run_name=name, nested=True):
                model.fit(prepare(train_df), train_df[data.TARGET])
                threshold = best_threshold(
                    val_df[data.TARGET], model.predict_proba(prepare(val_df))[:, 1]
                )
                metrics = evaluate(model, threshold, val_df)
                mlflow.log_param("threshold", threshold)
                mlflow.log_metrics({f"val_{k}": v for k, v in metrics.items()})
                results[name] = (metrics["cost"], threshold, model)

        winner = min(results, key=lambda n: results[n][0])
        _, threshold, model = results[winner]
        test_metrics = evaluate(model, threshold, test_df)
        mlflow.log_param("winner", winner)
        mlflow.log_metrics({f"test_{k}": v for k, v in test_metrics.items()})
        mlflow.log_metric("test_rule_cost", rule_cost(test_df))

        info = mlflow.sklearn.log_model(
            model,
            name="model",
            skops_trusted_types=TRUSTED_TYPES,
            registered_model_name=MODEL_NAME,
            input_example=prepare(test_df.head(3)),
            # Travels with the model file, so the API never needs a second source of truth.
            metadata={
                "threshold": threshold,
                "algorithm": winner,
                "run_id": parent.info.run_id,
                "reference": build_reference(train_df),
            },
        )
    version = str(info.registered_model_version)
    mlflow.MlflowClient().set_registered_model_alias(MODEL_NAME, "challenger", version)
    print(f"registered {MODEL_NAME} v{version} as challenger ({winner}, threshold {threshold})")
    for k, v in test_metrics.items():
        print(f"  test {k}: {v:.3f}")
    print(f"  test cost of the simple rule: {rule_cost(test_df):.3f}")
    return version
