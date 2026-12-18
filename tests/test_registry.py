from handset.registry import check_gate, export, rollback
from handset.train import (
    MODEL_NAME,
    TRUSTED_TYPES,
    best_threshold,
    candidates,
    cost,
    prepare,
    train,
)

GOOD = {"average_precision": 0.7, "recall": 0.8, "cost": 0.30}


def test_gate_accepts_a_better_model():
    assert check_gate(GOOD, rule=0.5, champion={"cost": 0.35}) == []


def test_gate_refuses_each_kind_of_bad_model():
    assert check_gate({**GOOD, "average_precision": 0.2}, 0.5, None)
    assert check_gate({**GOOD, "recall": 0.1}, 0.5, None)
    assert check_gate(GOOD, rule=0.2, champion=None)
    assert check_gate(GOOD, rule=0.5, champion={"cost": 0.1})


def test_cost_counts_missed_fraud_more():
    assert cost([1, 0], [False, False]) == 5.0  # one missed fraud in two rows
    assert cost([1, 0], [True, True]) == 0.5  # one false alarm in two rows


def test_threshold_separates_clear_scores():
    import numpy as np

    threshold = best_threshold([0, 0, 1, 1], np.array([0.1, 0.2, 0.7, 0.8]))
    assert 0.2 < threshold <= 0.7


def test_rollback_restores_the_previous_version(registry):
    from handset.registry import promote

    def champion():
        return str(registry.get_model_version_by_alias(MODEL_NAME, "champion").version)

    first = champion()
    second = train(rows=6000, seed=2, drift=True)
    assert promote()
    assert champion() == second
    rollback()
    assert champion() == first


def test_export_writes_a_loadable_model(registry, tmp_path):
    export(tmp_path / "model")
    assert (tmp_path / "model" / "MLmodel").exists()


def test_every_candidate_survives_saving_and_loading(tmp_path):
    """Only the winner gets saved, so a candidate that cannot be saved could hide for months."""
    import mlflow
    import numpy as np

    from handset import data

    df = data.generate(1000)
    for name, model in candidates(seed=1).items():
        model.fit(prepare(df), df[data.TARGET])
        path = str(tmp_path / name)
        mlflow.sklearn.save_model(model, path, skops_trusted_types=TRUSTED_TYPES)
        loaded = mlflow.sklearn.load_model(path)
        np.testing.assert_allclose(
            loaded.predict_proba(prepare(df)), model.predict_proba(prepare(df))
        )
