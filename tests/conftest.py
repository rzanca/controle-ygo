import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app as app_module  # noqa: E402
import database  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_estoque_ygo.db"
    monkeypatch.setattr(database, "DB_PATH", test_db)
    if hasattr(app_module, "DB_PATH"):
        monkeypatch.setattr(app_module, "DB_PATH", test_db)
    database.init_db()
    with TestClient(app_module.app) as c:
        yield c
