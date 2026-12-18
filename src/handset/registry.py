"""Promotion, rollback and export. Aliases decide what is live; versions never change."""

import shutil
from pathlib import Path

import mlflow
from mlflow.exceptions import MlflowException

from handset import data
from handset.train import MODEL_NAME, evaluate, rule_cost

MIN_AVERAGE_PRECISION = 0.50
MIN_RECALL = 0.70
MAX_COST_REGRESSION = 0.01  # a challenger may be at most this much costlier than the champion


def _version(client: mlflow.MlflowClient, alias: str) -> str | None:
    try:
        return str(client.get_model_version_by_alias(MODEL_NAME, alias).version)
    except MlflowException as exc:
        # Only "no such alias" means None. A network or auth error must not look like that.
        if exc.error_code in ("RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"):
            return None
        raise


def _load(version: str):
    uri = f"models:/{MODEL_NAME}/{version}"
    threshold = mlflow.models.get_model_info(uri).metadata["threshold"]
    return mlflow.sklearn.load_model(uri), threshold


def check_gate(new: dict, rule: float, champion: dict | None) -> list[str]:
    """Return the reasons to refuse. An empty list means the model may go live."""
    reasons = []
    if new["average_precision"] < MIN_AVERAGE_PRECISION:
        reasons.append(f"average precision {new['average_precision']:.3f} is too low")
    if new["recall"] < MIN_RECALL:
        reasons.append(f"recall {new['recall']:.3f} is too low")
    if new["cost"] >= rule:
        reasons.append(f"cost {new['cost']:.3f} does not beat the simple rule {rule:.3f}")
    if champion and new["cost"] > champion["cost"] + MAX_COST_REGRESSION:
        reasons.append(f"cost {new['cost']:.3f} is worse than champion {champion['cost']:.3f}")
    return reasons


def promote() -> bool:
    client = mlflow.MlflowClient()
    challenger = _version(client, "challenger")
    if challenger is None:
        raise SystemExit("no challenger: run 'handset train' first")
    champion = _version(client, "champion")
    if champion == challenger:
        print(f"v{challenger} is already champion")
        return True

    run = client.get_run(client.get_model_version(MODEL_NAME, challenger).run_id)
    p = run.data.params
    df = data.generate(int(p["rows"]), int(p["seed"]), p["drift"] == "True")
    if data.fingerprint(df) != run.data.tags["data_fingerprint"]:
        raise SystemExit("the rebuilt data differs from the training data: refusing to judge")
    _, _, test_df = data.split(df, int(p["seed"]))

    new = evaluate(*_load(challenger), test_df)
    old = evaluate(*_load(champion), test_df) if champion else None
    print(f"challenger v{challenger}: cost {new['cost']:.3f}, recall {new['recall']:.3f}")
    if old:
        print(f"champion   v{champion}: cost {old['cost']:.3f}, recall {old['recall']:.3f}")

    reasons = check_gate(new, rule_cost(test_df), old)
    client.set_model_version_tag(MODEL_NAME, challenger, "gate", "failed" if reasons else "passed")
    if reasons:
        print("GATE FAILED: " + "; ".join(reasons))
        return False
    if champion:
        client.set_registered_model_alias(MODEL_NAME, "previous", champion)
    client.set_registered_model_alias(MODEL_NAME, "champion", challenger)
    print(f"GATE PASSED: v{challenger} is now champion")
    return True


def rollback() -> None:
    client = mlflow.MlflowClient()
    previous, current = _version(client, "previous"), _version(client, "champion")
    if previous is None:
        raise SystemExit("nothing to roll back to")
    client.set_registered_model_alias(MODEL_NAME, "champion", previous)
    client.set_registered_model_alias(MODEL_NAME, "previous", current)
    print(f"champion: v{current} -> v{previous}")


def export(target: Path) -> None:
    """Copy the champion's files so they can be baked into a container image."""
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    mlflow.artifacts.download_artifacts(f"models:/{MODEL_NAME}@champion", dst_path=str(target))
    if not (target / "MLmodel").exists():
        raise SystemExit(f"export failed: no MLmodel file in {target}")
    print(f"exported champion to {target}")
