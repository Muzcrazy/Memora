from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated test data dir BEFORE importing app modules
_TEST_DIR = Path(tempfile.mkdtemp(prefix="memora_test_"))
os.environ["MEMORA_DATA_DIR"] = str(_TEST_DIR)

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
