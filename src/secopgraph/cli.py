"""Command-line entry points for local pipeline operations."""
import asyncio
import json
import sys

from secopgraph.config import settings
from secopgraph.graph.loader import GraphLoader
from secopgraph.ingest.backfill import CONTRACTS, backfill
from secopgraph.ingest.warehouse import RawWarehouse
from secopgraph.quality import warehouse_report
from secopgraph.stats.report import production_report


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "help"
    if command in {"backfill", "incremental"}:
        print(asyncio.run(backfill()))
    elif command == "graph":
        warehouse = RawWarehouse(settings.postgres_dsn)
        loader = GraphLoader(
            settings.neo4j_uri,
            settings.neo4j_user,
            settings.neo4j_password,
            settings.postgres_dsn,
        )
        try:
            counts = loader.load_awards(warehouse.payload_rows(CONTRACTS))
            statuses = loader.run_gds()
            print(json.dumps({"nodes": counts.nodes, "edges": counts.edges, "gds": statuses}))
        finally:
            loader.close()
    elif command == "checks":
        print(json.dumps(warehouse_report(settings.postgres_dsn), default=str))
    elif command == "stats":
        print(json.dumps(production_report(settings.postgres_dsn), default=str))
    else:
        print("Usage: python -m secopgraph.cli [backfill|incremental|graph]")


if __name__ == "__main__":
    main()
