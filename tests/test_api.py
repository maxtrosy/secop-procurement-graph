"""FastAPI endpoint tests over a small privacy-safe JSONL fixture."""
import json

import pytest
from fastapi.testclient import TestClient

from secopgraph.api import app
from secopgraph.config import settings


def _write_fixture(tmp_path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    rows = [
        {"nit_entidad": "E1", "contractor_key": "NIT 9001",
         "valor_del_contrato": 100, "id_contrato": "C1"},
        {"nit_entidad": "E1", "contractor_key": "NIT 9002",
         "valor_del_contrato": 200, "id_contrato": "C2"},
        {"nit_entidad": "E2", "contractor_key": "NIT 9001",
         "valor_del_contrato": 300, "id_contrato": "C3"},
    ]
    (raw / "jbjy-vk9h.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )


def test_api_endpoints_return_typed_fixture_results(tmp_path, monkeypatch) -> None:
    _write_fixture(tmp_path)
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    client = TestClient(app)

    summary = client.get("/entities/E1/summary")
    assert summary.status_code == 200
    assert summary.json()["contracts"] == 2
    assert summary.json()["contractor_hhi"] == pytest.approx(5 / 9)

    flags = client.get("/entities/E1/red-flags")
    assert flags.status_code == 200
    assert "hhi" in flags.json()["indicators"]
    assert "not evidence" in flags.json()["disclaimer"]

    network = client.get("/contractors/NIT 9001/network?offset=0&limit=1")
    assert network.status_code == 200
    assert network.json()["entities"] == ["E1"]
    assert network.json()["total"] == 2

    benford_response = client.get("/stats/benford")
    assert benford_response.status_code == 200
    assert benford_response.json()["n"] == 3

    assert client.get("/health").json()["status"] == "ok"


def test_api_returns_404_for_unknown_entity(tmp_path, monkeypatch) -> None:
    _write_fixture(tmp_path)
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    assert TestClient(app).get("/entities/unknown/summary").status_code == 404
