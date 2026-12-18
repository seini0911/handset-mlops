"""The scoring API."""

import hmac
import os
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from typing import Annotated, Literal

import mlflow
import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from mlflow.models import Model
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, ConfigDict, Field

from handset.drift import drift_scores
from handset.train import prepare

REQUESTS = Counter("handset_requests_total", "HTTP requests", ["path", "status"])
LATENCY = Histogram(
    "handset_predict_seconds",
    "Time to score one registration",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5),
)
DECISIONS = Counter("handset_decisions_total", "Decisions returned", ["decision"])
SCORES = Histogram("handset_score", "Fraud scores", buckets=[i / 10 for i in range(1, 11)])
DRIFT = Gauge("handset_feature_psi", "Drift of each input against training data", ["feature"])
MODEL_INFO = Gauge("handset_model_info", "The model being served", ["algorithm", "run_id"])

WINDOW = 1000  # recent requests compared with training data
MIN_WINDOW = 300  # PSI on fewer rows is mostly noise
RECOMPUTE_EVERY = 50


class Registration(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a misspelled field is an error, not a default

    price_ratio: float = Field(ge=0, le=10, description="Declared value / market value")
    days_since_import: int = Field(ge=0, le=10_000)
    sim_swaps_30d: int = Field(ge=0, le=1_000)
    subscribers_30d: int = Field(ge=0, le=10_000)
    imei_seen_count: int = Field(ge=1, le=10_000)
    luhn_valid: bool
    tac_known: bool
    importer_flagged: bool
    channel: Literal["official", "retail", "informal"]


class Prediction(BaseModel):
    score: float
    decision: Literal["review", "accept"]
    threshold: float
    model_run_id: str


class Service:
    def __init__(self, uri: str):
        # Read the model file itself. mlflow.models.get_model_info() would contact a tracking
        # server, and in production there is none.
        self.metadata = Model.load(uri).metadata
        self.model = mlflow.sklearn.load_model(uri)
        self.window: deque[dict] = deque(maxlen=WINDOW)
        self.seen = 0
        self.lock = threading.Lock()  # FastAPI runs sync endpoints in several threads
        MODEL_INFO.labels(self.metadata["algorithm"], self.metadata["run_id"]).set(1)

    def score(self, row: dict) -> float:
        return float(self.model.predict_proba(prepare(pd.DataFrame([row])))[0, 1])

    def observe(self, row: dict) -> None:
        with self.lock:
            self.window.append(row)
            self.seen += 1
            due = len(self.window) >= MIN_WINDOW and self.seen % RECOMPUTE_EVERY == 0
            rows = list(self.window) if due else None
        if rows:
            for feature, value in drift_scores(
                self.metadata["reference"], pd.DataFrame(rows)
            ).items():
                DRIFT.labels(feature).set(value)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Fail at startup, not on the first customer request.
    if not os.environ.get("HANDSET_API_KEY"):
        raise RuntimeError("HANDSET_API_KEY is not set")
    app.state.service = Service(os.environ.get("MODEL_URI", "/app/model"))
    yield


app = FastAPI(title="Handset fraud scoring", lifespan=lifespan)


@app.middleware("http")
async def count_requests(request: Request, call_next):
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        # Use the route template. Raw paths would let a scanner create endless time series.
        route = request.scope.get("route")
        REQUESTS.labels(getattr(route, "path", "unmatched"), status).inc()


def require_key(x_api_key: Annotated[str, Header()] = "") -> None:
    expected = os.environ["HANDSET_API_KEY"]
    if not hmac.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(401, "invalid API key")


@app.post("/predict", dependencies=[Depends(require_key)])
def predict(registration: Registration, request: Request) -> Prediction:
    service: Service = request.app.state.service
    row = registration.model_dump()
    start = time.perf_counter()
    score = service.score(row)
    LATENCY.observe(time.perf_counter() - start)

    threshold = service.metadata["threshold"]
    decision = "review" if score >= threshold else "accept"
    SCORES.observe(score)
    DECISIONS.labels(decision).inc()
    service.observe(row)
    return Prediction(
        score=round(score, 4),
        decision=decision,
        threshold=threshold,
        model_run_id=service.metadata["run_id"],
    )


@app.get("/healthz")
def healthz() -> dict:
    """The process is alive, and because the model loads at startup, it is ready too."""
    return {"status": "ok"}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
