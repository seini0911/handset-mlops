"""Synthetic data. No real IMEI, person, importer or operator appears here.

The same (rows, seed, drift) always gives the same table, so a training run can be
reproduced from three logged parameters.
"""

import hashlib

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

NUMERIC = [
    "price_ratio",  # declared value / market value
    "days_since_import",
    "sim_swaps_30d",
    "subscribers_30d",  # distinct subscribers seen on the device
    "imei_seen_count",  # places the same IMEI appeared at the same time
]
BINARY = ["luhn_valid", "tac_known", "importer_flagged"]
CATEGORICAL = ["channel"]
CHANNELS = ["official", "retail", "informal"]
FEATURES = NUMERIC + BINARY + CATEGORICAL
TARGET = "fraud"


def generate(rows: int = 20_000, seed: int = 42, drift: bool = False) -> pd.DataFrame:
    """Create registrations. drift=True imitates a market change: more informal sales,
    lower declared prices and more SIM swapping."""
    rng = np.random.default_rng(seed)
    channel_p = [0.25, 0.30, 0.45] if drift else [0.50, 0.35, 0.15]
    df = pd.DataFrame(
        {
            "price_ratio": rng.normal(0.70 if drift else 0.90, 0.18, rows).clip(0.05, 2.0),
            "days_since_import": rng.exponential(60, rows).round().clip(0, 720).astype(int),
            "sim_swaps_30d": rng.poisson(1.6 if drift else 0.6, rows),
            "subscribers_30d": 1 + rng.poisson(0.4, rows),
            "imei_seen_count": 1 + rng.binomial(3, 0.04, rows),
            "luhn_valid": rng.random(rows) > 0.02,
            "tac_known": rng.random(rows) > 0.04,
            "importer_flagged": rng.random(rows) < 0.06,
            "channel": rng.choice(CHANNELS, rows, p=channel_p),
        }
    )
    # The hidden rule that decides fraud. A real project never gets to see this.
    logit = (
        -5.2
        + 3.5 * (0.9 - df["price_ratio"]).clip(lower=0) / 0.3
        + 0.45 * df["sim_swaps_30d"]
        + 0.50 * (df["subscribers_30d"] - 1)
        + 1.8 * (df["imei_seen_count"] - 1)
        + 2.5 * ~df["luhn_valid"]
        + 1.8 * ~df["tac_known"]
        + 1.6 * df["importer_flagged"]
        + df["channel"].map({"official": 0.0, "retail": 0.3, "informal": 1.2})
        # An interaction: many swaps on a freshly imported phone is worse than either alone.
        + 1.5 * ((df["sim_swaps_30d"] >= 2) & (df["days_since_import"] < 30))
    )
    df[TARGET] = (rng.random(rows) < 1 / (1 + np.exp(-logit))).astype(int)
    return df


def validate(df: pd.DataFrame) -> None:
    """Stop the pipeline on bad data instead of training a bad model quietly."""
    missing = set(FEATURES + [TARGET]) - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    if df[FEATURES + [TARGET]].isna().any().any():
        raise ValueError("null values found")
    if not df["price_ratio"].between(0, 10).all():
        raise ValueError("price_ratio outside 0..10")
    if (df[["days_since_import", "sim_swaps_30d"]] < 0).any().any():
        raise ValueError("negative counts found")
    if not df["channel"].isin(CHANNELS).all():
        raise ValueError("unknown channel")
    if not 0.01 <= df[TARGET].mean() <= 0.60:
        raise ValueError(f"fraud rate {df[TARGET].mean():.3f} is implausible")


def split(df: pd.DataFrame, seed: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """60% train, 20% validation (choose model and threshold), 20% test (final judgement)."""
    train, rest = train_test_split(df, test_size=0.4, random_state=seed, stratify=df[TARGET])
    val, test = train_test_split(rest, test_size=0.5, random_state=seed, stratify=rest[TARGET])
    return train, val, test


def fingerprint(df: pd.DataFrame) -> str:
    """Short hash of the table's contents, logged with every run."""
    return hashlib.sha256(pd.util.hash_pandas_object(df).to_numpy().tobytes()).hexdigest()[:16]
