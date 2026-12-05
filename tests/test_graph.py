"""Graph mapping tests plus an opt-in Neo4j integration test."""
import os

import pytest

from secopgraph.graph.loader import GraphLoader, award_record


def test_award_record_uses_only_scrubbed_identifiers() -> None:
    record = award_record({
        "entity_id": "E1", "contractor_key": "Persona natural #abcd1234",
        "id_contrato": "C1", "valor_del_contrato": 10,
    })
    assert record == {
        "entity_id": "E1", "contractor_id": "Persona natural #abcd1234",
        "contract_id": "C1", "value": 10.0, "date": None,
    }


@pytest.mark.skipif(
    not os.getenv("NEO4J_INTEGRATION"), reason="requires a running Neo4j GDS instance"
)
def test_neo4j_merge_is_idempotent() -> None:
    loader = GraphLoader(
        os.environ["NEO4J_URI"], os.getenv("NEO4J_USER", "neo4j"),
        os.environ["NEO4J_PASSWORD"], os.environ["POSTGRES_DSN"],
    )
    rows = [{"entity_id": "E1", "contractor_id": "NIT 1", "contract_id": "C1", "value": 10}]
    try:
        first = loader.load_awards(rows)
        second = loader.load_awards(rows)
        assert second == first
    finally:
        loader.close()
