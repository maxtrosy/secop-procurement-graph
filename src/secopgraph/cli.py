"""Command-line entry points for local pipeline operations."""
import asyncio
import sys

from secopgraph.ingest.backfill import backfill


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "help"
    if command in {"backfill", "incremental"}:
        print(asyncio.run(backfill()))
    elif command == "graph":
        print(
            "Graph load is not yet available: the initial implementation currently "
            "exports scrubbed data only."
        )
    elif command == "checks":
        print(
            "Data-quality checks are not yet available: the warehouse load "
            "is the current boundary."
        )
    else:
        print("Usage: python -m secopgraph.cli [backfill|incremental|graph]")


if __name__ == "__main__":
    main()
