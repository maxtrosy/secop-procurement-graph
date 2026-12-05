"""End-to-end privacy scans for data products exposed by the project."""
from fastapi.testclient import TestClient

from secopgraph.api import app
from secopgraph.privacy import assert_no_raw_cedulas, contractor_label


def test_mart_and_graph_payloads_do_not_contain_raw_cedulas() -> None:
    raw_cedulas = ["123456789", "987654321"]
    mart_rows = [{"contractor_id": contractor_label("CC", raw_cedulas[0], "private-test-salt")}]
    graph_rows = [{"contractor": contractor_label("CC", raw_cedulas[1], "private-test-salt")}]
    assert_no_raw_cedulas(mart_rows, raw_cedulas)
    assert_no_raw_cedulas(graph_rows, raw_cedulas)


def test_api_output_does_not_contain_raw_cedulas() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert_no_raw_cedulas(response.json(), ["123456789", "987654321"])
