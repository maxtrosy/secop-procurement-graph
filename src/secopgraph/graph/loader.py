"""Idempotent Neo4j award graph loading and optional GDS analytics."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from neo4j import Driver, GraphDatabase
from sqlalchemy import Column, DateTime, Float, MetaData, String, Table, create_engine

_metadata = MetaData()
graph_results = Table(
    "graph_results",
    _metadata,
    Column("algorithm", String(40), primary_key=True),
    Column("node_id", String(255), primary_key=True),
    Column("related_node_id", String(255), primary_key=True, default=""),
    Column("score", Float),
    Column("community_id", String(255)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    schema="analytics",
)

AWARD_BATCH_CYPHER = """
UNWIND $rows AS row
MERGE (entity:Entity {id: row.entity_id})
MERGE (contractor:Contractor {id: row.contractor_id})
MERGE (entity)-[award:AWARDED {contract_id: row.contract_id}]->(contractor)
SET award.value = row.value, award.date = row.date
"""

GRAPH_CONSTRAINTS = (
    "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT contractor_id IF NOT EXISTS FOR (n:Contractor) REQUIRE n.id IS UNIQUE",
    "CREATE INDEX award_contract IF NOT EXISTS FOR ()-[r:AWARDED]-() ON (r.contract_id)",
)


@dataclass(frozen=True)
class GraphCounts:
    """Node and relationship counts returned after a graph load."""

    nodes: int
    edges: int


def award_record(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """Map a scrubbed warehouse row to the graph's public identifiers."""
    entity_id = row.get("entity_id") or row.get("nit_entidad")
    contractor_id = row.get("contractor_id") or row.get("contractor_key")
    contract_id = row.get("contract_id") or row.get("id_contrato")
    if not entity_id or not contractor_id or not contract_id:
        return None
    value = row.get("value") or row.get("amount_cop") or row.get("valor_del_contrato")
    when = row.get("date") or row.get("signed_date") or row.get("fecha_de_firma")
    return {
        "entity_id": str(entity_id),
        "contractor_id": str(contractor_id),
        "contract_id": str(contract_id),
        "value": float(str(value)) if value not in (None, "") else None,
        "date": str(when) if when not in (None, "") else None,
    }


class GraphLoader:
    """Load award relationships and persist GDS scores to PostgreSQL."""

    def __init__(self, uri: str, user: str, password: str, postgres_dsn: str) -> None:
        self.driver: Driver = GraphDatabase.driver(uri, auth=(user, password))
        self.engine = create_engine(postgres_dsn, future=True)
        if self.engine.dialect.name == "sqlite":
            self.engine = self.engine.execution_options(
                schema_translate_map={"raw": None, "analytics": None}
            )
        _metadata.create_all(self.engine)

    def close(self) -> None:
        """Close the Neo4j driver."""
        self.driver.close()

    def load_awards(
        self, rows: Iterable[Mapping[str, Any]], batch_size: int = 10_000
    ) -> GraphCounts:
        """MERGE scrubbed award rows in bounded batches and return graph counts."""
        records = [record for row in rows if (record := award_record(row))]
        with self.driver.session() as session:
            for statement in GRAPH_CONSTRAINTS:
                session.run(statement).consume()
            for start in range(0, len(records), batch_size):
                session.run(AWARD_BATCH_CYPHER, rows=records[start:start + batch_size]).consume()
            result = session.run(
                "MATCH (n) WHERE n:Entity OR n:Contractor RETURN count(n) AS nodes"
            ).single()
            edge_result = session.run("MATCH ()-[r:AWARDED]->() RETURN count(r) AS edges").single()
        return GraphCounts(nodes=int(result["nodes"] if result else 0),
                           edges=int(edge_result["edges"] if edge_result else 0))

    def run_gds(self, graph_name: str = "secop_awards") -> dict[str, str]:
        """Run PageRank, Louvain and Node Similarity when the GDS plugin is available.

        Each algorithm is isolated so a plugin/version limitation is reported without
        discarding successful results from the other algorithms.
        """
        statuses: dict[str, str] = {}
        with self.driver.session() as session:
            try:
                session.run(f"CALL gds.graph.drop('{graph_name}', false)").consume()
            except Exception:
                pass
            try:
                session.run(
                    "CALL gds.graph.project($name, ['Entity', 'Contractor'], "
                    "{AWARDED: {orientation: 'NATURAL'}})", name=graph_name
                ).consume()
            except Exception as exc:
                return {"projection": f"unavailable: {exc.__class__.__name__}"}
            statements = {
                "pagerank": (
                    "CALL gds.pageRank.stream($name) YIELD nodeId, score "
                    "RETURN gds.util.asNode(nodeId).id AS node_id, score"
                ),
                "louvain": (
                    "CALL gds.louvain.stream($name) YIELD nodeId, communityId "
                    "RETURN gds.util.asNode(nodeId).id AS node_id, communityId"
                ),
                "node_similarity": (
                    "CALL gds.nodeSimilarity.stream($name) YIELD node1, node2, similarity "
                    "RETURN gds.util.asNode(node1).id AS node_id, "
                    "gds.util.asNode(node2).id AS related_node_id, similarity AS score"
                ),
            }
            for algorithm, statement in statements.items():
                try:
                    rows = [record.data() for record in session.run(statement, name=graph_name)]
                    self._write_results(algorithm, rows)
                    statuses[algorithm] = f"ok:{len(rows)}"
                except Exception as exc:
                    statuses[algorithm] = f"unavailable: {exc.__class__.__name__}"
            try:
                session.run("CALL gds.graph.drop($name)", name=graph_name).consume()
            except Exception:
                pass
        return statuses

    def _write_results(self, algorithm: str, rows: Iterable[Mapping[str, Any]]) -> None:
        now = datetime.now().astimezone()
        values = [
            {
                "algorithm": algorithm,
                "node_id": str(row.get("node_id")),
                "related_node_id": str(row.get("related_node_id") or ""),
                "score": float(row["score"]) if row.get("score") is not None else None,
                "community_id": (
                    str(row["communityId"]) if row.get("communityId") is not None else None
                ),
                "created_at": now,
            }
            for row in rows
            if row.get("node_id") is not None
        ]
        if not values:
            return
        with self.engine.begin() as connection:
            for value in values:
                connection.execute(graph_results.delete().where(
                    graph_results.c.algorithm == value["algorithm"],
                    graph_results.c.node_id == value["node_id"],
                    graph_results.c.related_node_id == value["related_node_id"],
                ))
                connection.execute(graph_results.insert().values(value))
