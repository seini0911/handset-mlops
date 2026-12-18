"""Send synthetic traffic to a running API."""

import os
from collections import Counter

import httpx

from handset import data


def simulate(url: str, count: int, drift: bool) -> None:
    key = os.environ.get("HANDSET_API_KEY")
    if not key:
        raise SystemExit("set HANDSET_API_KEY to the value the API uses")
    # A seed never used for training, so this is unseen traffic.
    rows = data.generate(count, seed=777, drift=drift)[data.FEATURES].to_dict("records")
    decisions: Counter = Counter()
    with httpx.Client(base_url=url, headers={"X-API-Key": key}, timeout=60) as client:
        for row in rows:
            response = client.post("/predict", json=row)
            response.raise_for_status()
            decisions[response.json()["decision"]] += 1
    print(f"sent {count} requests (drift={drift}): {dict(decisions)}")
