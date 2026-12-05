"""Audited, idempotent raw storage for SECOP source records."""
from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Column,
    Date,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    func,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

_metadata = MetaData()
raw_records = Table(
    "raw_records",
    _metadata,
    Column("dataset", String(40), primary_key=True),
    Column("source_key", String(255), primary_key=True),
    Column("source_updated_at", DateTime(timezone=True)),
    Column("department", String(120)),
    Column("source_date", Date),
    Column("amount_cop", Float),
    Column("payload_json", JSON().with_variant(JSONB, "postgresql"), nullable=False),
    Column("loaded_at", DateTime(timezone=True), nullable=False),
    schema="raw",
)

load_audit = Table(
    "load_audit",
    _metadata,
    Column("run_id", String(36), primary_key=True),
    Column("dataset", String(40), nullable=False),
    Column("window_start", DateTime(timezone=True)),
    Column("window_end", DateTime(timezone=True)),
    Column("rows", Integer, nullable=False, default=0),
    Column("inserted", Integer, nullable=False, default=0),
    Column("updated", Integer, nullable=False, default=0),
    Column("status", String(20), nullable=False),
    Column("duration_seconds", Float, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    schema="raw",
)


@dataclass(frozen=True)
class UpsertResult:
    """Counts recorded for one audited source load."""

    run_id: str
    dataset: str
    rows: int
    inserted: int
    updated: int
    status: str
    duration_seconds: float


def _parse_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    text = str(value).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _parse_date(value: Any) -> date | None:
    parsed = _parse_datetime(value)
    return parsed.date() if parsed else None


def source_key(dataset: str, row: Mapping[str, Any]) -> str:
    """Return a deterministic source key, hashing a canonical fallback when needed."""
    candidates = ("id_contrato", "id_del_proceso")
    for candidate in candidates:
        value = row.get(candidate)
        if value not in (None, ""):
            return str(value).strip()
    canonical = json.dumps(dict(row), sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(f"{dataset}:{canonical}".encode()).hexdigest()


def source_updated_at(row: Mapping[str, Any]) -> datetime | None:
    """Extract the source watermark from the live dataset's update/publication fields."""
    for field in ("ultima_actualizacion", "fecha_de_ultima_publicaci", "fecha_de_firma",
                  "fecha_de_publicacion_del"):
        parsed = _parse_datetime(row.get(field))
        if parsed:
            return parsed
    return None


class RawWarehouse:
    """Store scrubbed source rows with idempotent upserts and load audit records."""

    def __init__(self, dsn: str) -> None:
        self.engine = create_engine(dsn, future=True)
        if self.engine.dialect.name == "sqlite":
            self.engine = self.engine.execution_options(
                schema_translate_map={"raw": None, "analytics": None}
            )
        _metadata.create_all(self.engine)

    def watermark(self, dataset: str) -> datetime | None:
        """Return the latest source update timestamp loaded for a dataset."""
        with self.engine.connect() as connection:
            value = connection.execute(
                select(func.max(raw_records.c.source_updated_at)).where(
                    raw_records.c.dataset == dataset
                )
            ).scalar_one_or_none()
            if value is not None and value.tzinfo is None:
                value = value.replace(tzinfo=UTC)
            return value

    def count(self, dataset: str | None = None) -> int:
        """Return raw row count, optionally limited to one dataset."""
        statement = select(func.count()).select_from(raw_records)
        if dataset:
            statement = statement.where(raw_records.c.dataset == dataset)
        with self.engine.connect() as connection:
            return int(connection.execute(statement).scalar_one())

    def payload_rows(self, dataset: str) -> list[dict[str, Any]]:
        """Return privacy-scrubbed payloads for downstream graph/statistics jobs."""
        statement = select(raw_records.c.payload_json).where(raw_records.c.dataset == dataset)
        with self.engine.connect() as connection:
            payloads: list[dict[str, Any]] = []
            payloads_raw: list[Any] = list(connection.execute(statement).scalars())
            for payload in payloads_raw:
                payloads.append(dict(payload))
            return payloads

    def load(
        self,
        dataset: str,
        rows: Iterable[Mapping[str, Any]],
        window_start: datetime | None = None,
        window_end: datetime | None = None,
    ) -> UpsertResult:
        """Upsert rows and persist one load_audit record.

        A source key is unique per dataset. Existing rows are updated in place, making
        reruns idempotent while retaining the newest source payload and watermark.
        """
        started = time.perf_counter()
        # Keep the last occurrence when a source page repeats a key.
        materialized_by_key = {source_key(dataset, row): row for row in rows}
        keys = list(materialized_by_key)
        materialized = [materialized_by_key[key] for key in keys]
        with self.engine.begin() as connection:
            existing: set[str] = set(
                connection.execute(
                    select(raw_records.c.source_key).where(
                        raw_records.c.dataset == dataset,
                        raw_records.c.source_key.in_(keys or [""]),
                    )
                ).scalars()
            )
            values = [
                {
                    "dataset": dataset,
                    "source_key": key,
                    "source_updated_at": source_updated_at(row),
                    "department": row.get("departamento") or row.get("departamento_entidad"),
                    "source_date": _parse_date(
                        row.get("fecha_de_firma") or row.get("fecha_de_publicacion_del")
                    ),
                    "amount_cop": _number(row.get("valor_del_contrato") or row.get("precio_base")),
                    "payload_json": dict(row),
                    "loaded_at": datetime.now().astimezone(),
                }
                for key, row in zip(keys, materialized, strict=True)
            ]
            if values:
                statement: Any
                if self.engine.dialect.name == "postgresql":
                    statement = postgres_insert(raw_records).values(values)
                else:
                    statement = sqlite_insert(raw_records).values(values)
                update_values = {
                    "source_updated_at": statement.excluded.source_updated_at,
                    "department": statement.excluded.department,
                    "source_date": statement.excluded.source_date,
                    "amount_cop": statement.excluded.amount_cop,
                    "payload_json": statement.excluded.payload_json,
                    "loaded_at": statement.excluded.loaded_at,
                }
                statement = statement.on_conflict_do_update(
                    index_elements=[raw_records.c.dataset, raw_records.c.source_key],
                    set_=update_values,
                )
                connection.execute(statement)
            duration = time.perf_counter() - started
            run_id = str(uuid4())
            inserted = len([key for key in keys if key not in existing])
            updated = len([key for key in keys if key in existing])
            audit = {
                "run_id": run_id,
                "dataset": dataset,
                "window_start": window_start,
                "window_end": window_end,
                "rows": len(values),
                "inserted": inserted,
                "updated": updated,
                "status": "success",
                "duration_seconds": duration,
                "created_at": datetime.now().astimezone(),
            }
            connection.execute(load_audit.insert().values(audit))
        return UpsertResult(
            run_id=run_id, dataset=dataset, rows=len(values),
            inserted=inserted, updated=updated, status="success",
            duration_seconds=duration,
        )


def _number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(str(value).replace(",", "").replace("$", "").strip())
    except ValueError:
        return None
