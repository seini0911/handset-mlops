import pytest

from handset import data
from handset.drift import build_reference, drift_scores, psi


def test_same_seed_gives_same_data():
    assert data.fingerprint(data.generate(500, 3)) == data.fingerprint(data.generate(500, 3))
    assert data.fingerprint(data.generate(500, 3)) != data.fingerprint(data.generate(500, 4))


def test_split_has_no_overlap():
    df = data.generate(1000)
    parts = data.split(df, 1)
    assert sum(len(p) for p in parts) == 1000
    assert len(set().union(*(p.index for p in parts))) == 1000


@pytest.mark.parametrize(
    ("column", "value"),
    [("channel", "unknown"), ("price_ratio", None), ("sim_swaps_30d", -1)],
)
def test_bad_data_is_refused(column, value):
    df = data.generate(500)
    df.loc[0, column] = value
    with pytest.raises(ValueError):
        data.validate(df)


def test_psi_is_zero_for_identical_shares():
    assert psi([0.5, 0.5], [0.5, 0.5]) == 0


def test_drift_is_detected_only_when_present():
    reference = build_reference(data.generate(10_000, 1))
    same = drift_scores(reference, data.generate(1000, 2))
    changed = drift_scores(reference, data.generate(1000, 2, drift=True))
    assert max(same.values()) < 0.1
    assert changed["channel"] > 0.2
    assert changed["price_ratio"] > 0.2
    assert changed["luhn_valid"] < 0.1  # this input did not change
