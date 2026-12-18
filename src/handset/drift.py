"""Drift detection with the Population Stability Index (PSI).

PSI compares how live traffic is spread over bins with how training data was spread.
Common rule of thumb: below 0.1 stable, 0.1 to 0.2 watch, above 0.2 investigate.
"""

import numpy as np
import pandas as pd

from handset.data import BINARY, CATEGORICAL, NUMERIC

EPSILON = 1e-4  # avoids log(0) when a bin is empty


def build_reference(df: pd.DataFrame, bins: int = 5) -> dict:
    """Summarise training data. This is stored with the model; the raw rows are not."""
    ref: dict = {}
    for col in NUMERIC:
        inner = np.unique(np.quantile(df[col], np.linspace(0, 1, bins + 1)[1:-1]))
        ref[col] = {"edges": inner.tolist(), "p": _numeric_share(df[col], inner).tolist()}
    for col in BINARY + CATEGORICAL:
        share = df[col].astype(str).value_counts(normalize=True)
        ref[col] = {"values": share.index.tolist(), "p": share.tolist()}
    return ref


def _numeric_share(values: pd.Series, edges) -> np.ndarray:
    idx = np.searchsorted(np.asarray(edges), values.to_numpy(), side="left")
    return np.bincount(idx, minlength=len(edges) + 1) / len(values)


def psi(expected, actual) -> float:
    e = np.clip(np.asarray(expected, dtype=float), EPSILON, None)
    a = np.clip(np.asarray(actual, dtype=float), EPSILON, None)
    return float(np.sum((a - e) * np.log(a / e)))


def drift_scores(reference: dict, live: pd.DataFrame) -> dict[str, float]:
    scores = {}
    for col, ref in reference.items():
        if "edges" in ref:
            actual = _numeric_share(live[col], ref["edges"])
        else:
            share = live[col].astype(str).value_counts(normalize=True)
            actual = [share.get(v, 0.0) for v in ref["values"]]
        scores[col] = psi(ref["p"], actual)
    return scores
