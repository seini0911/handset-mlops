import os

import pytest

KEY = "test-key"


@pytest.fixture(scope="session")
def registry(tmp_path_factory):
    """A throwaway MLflow registry holding one promoted model."""
    import mlflow

    from handset.registry import promote
    from handset.train import train

    root = tmp_path_factory.mktemp("mlflow")
    old = os.getcwd()
    os.chdir(root)  # MLflow puts model files under the current folder
    mlflow.set_tracking_uri(f"sqlite:///{(root / 'test.db').as_posix()}")
    train(rows=6000, seed=1, drift=False)
    assert promote()
    yield mlflow.MlflowClient()
    os.chdir(old)


@pytest.fixture(scope="session")
def client(registry):
    from fastapi.testclient import TestClient

    from handset.api import app

    os.environ["HANDSET_API_KEY"] = KEY
    os.environ["MODEL_URI"] = "models:/handset-fraud@champion"
    with TestClient(app) as test_client:
        yield test_client
