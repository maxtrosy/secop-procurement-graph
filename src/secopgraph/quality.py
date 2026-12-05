"""Auditable data-quality checks for the raw warehouse."""
from __future__ import annotations

from datetime import datetime
from typing import Any, cast

from sqlalchemy import create_engine, func, select

from secopgraph.ingest.warehouse import load_audit, raw_records


def warehouse_report(dsn: str) -> dict[str, Any]:
    """Return row counts, missingness and audit totals without exposing payloads."""
    engine = create_engine(dsn, future=True)
    datasets: dict[str, dict[str, Any]] = {}
    with engine.connect() as connection:
        dataset_values: list[Any] = list(
            connection.execute(select(raw_records.c.dataset).distinct()).scalars()
        )
        dataset_names = [str(value) for value in dataset_values]
        for dataset in sorted(dataset_names):
            total, with_amount, with_department, latest = connection.execute(
                select(
                    func.count(),
                    func.count(raw_records.c.amount_cop),
                    func.count(raw_records.c.department),
                    func.max(raw_records.c.source_updated_at),
                ).where(raw_records.c.dataset == dataset)
            ).one()
            audit_rows, inserted, updated, runs = connection.execute(
                select(
                    func.coalesce(func.sum(load_audit.c.rows), 0),
                    func.coalesce(func.sum(load_audit.c.inserted), 0),
                    func.coalesce(func.sum(load_audit.c.updated), 0),
                    func.count(),
                ).where(load_audit.c.dataset == dataset)
            ).one()
            total_int = int(cast(Any, total) or 0)
            datasets[dataset] = {
                "rows": total_int,
                "missing_amount": total_int - int(cast(Any, with_amount) or 0),
                "missing_department": total_int - int(cast(Any, with_department) or 0),
                "latest_source_updated_at": (
                    latest.isoformat() if isinstance(latest, datetime) else None
                ),
                "audit_rows": int(cast(Any, audit_rows) or 0),
                "audit_inserted": int(cast(Any, inserted) or 0),
                "audit_updated": int(cast(Any, updated) or 0),
                "audit_runs": int(cast(Any, runs) or 0),
            }
    engine.dispose()
    return {"datasets": datasets}
