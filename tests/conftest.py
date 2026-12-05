import os, sys, tempfile
os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["MAX_EXCURSION_SECONDS"] = "30"
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from fastapi.testclient import TestClient
from backend.main import app


@pytest.fixture()
def client():
    c = TestClient(app)
    c.post("/api/reset")
    return c
