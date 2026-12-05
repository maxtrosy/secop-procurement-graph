"""Read-only API over the latest privacy-scrubbed export."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from secopgraph.config import settings
from secopgraph.stats.metrics import benford, hhi

DISCLAIMER = (
    "Statistical red flags are signals for review, not evidence of corruption or wrongdoing."
)
app = FastAPI(
    title="SECOP Procurement Review Signals",
    version="0.1.0",
    description=DISCLAIMER,
)


class EntitySummary(BaseModel):
    """Summary metrics for one public contracting entity."""

    entity_id: str
    contracts: int
    total_value_cop: float
    contractor_hhi: float | None
    missing_amount_share: float
    missing_contractor_share: float
    disclaimer: str = DISCLAIMER


class RedFlagResponse(BaseModel):
    """Transparent component values returned for review, not an accusation."""

    entity_id: str
    indicators: dict[str, float | int | None]
    score: float | None = None
    disclaimer: str = DISCLAIMER


class NetworkResponse(BaseModel):
    """Paginated entity neighborhood for a pseudonymized contractor."""

    contractor_id: str
    entities: list[str]
    total: int
    offset: int
    limit: int
    disclaimer: str = DISCLAIMER


class BenfordResponse(BaseModel):
    """First-digit conformity metrics."""

    n: int
    chi_square: float
    p_value: float
    mad: float
    disclaimer: str = DISCLAIMER


def _read_jsonl(filename: str) -> list[dict[str, Any]]:
    path = Path(settings.data_dir) / "raw" / filename
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def _contracts() -> list[dict[str, Any]]:
    rows = _read_jsonl("jbjy-vk9h.jsonl")
    # Incremental exports append updated rows; expose one latest row per key.
    deduped: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = str(row.get("id_contrato") or row.get("id_del_proceso") or len(deduped))
        deduped[key] = row
    return list(deduped.values())


def _number(value: Any) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


@app.get("/health")
def health() -> dict[str, str]:
    """Report API liveness and keep the interpretation disclaimer visible."""
    return {"status": "ok", "disclaimer": DISCLAIMER}


@app.get("/entities/{entity_id}/summary", response_model=EntitySummary)
def entity_summary(entity_id: str) -> EntitySummary:
    """Return auditable amount, missingness and contractor concentration metrics."""
    rows = [row for row in _contracts() if str(row.get("nit_entidad")) == entity_id]
    if not rows:
        raise HTTPException(404, "Entity not found in loaded region data")
    amount_values = [_number(row.get("valor_del_contrato")) for row in rows]
    amounts = [value for value in amount_values if value is not None]
    contractor_spend: dict[str, float] = {}
    for row, amount in zip(rows, amount_values, strict=True):
        key = row.get("contractor_key")
        if key and amount is not None:
            contractor_spend[str(key)] = contractor_spend.get(str(key), 0) + amount
    return EntitySummary(
        entity_id=entity_id,
        contracts=len(rows),
        total_value_cop=sum(amounts),
        contractor_hhi=hhi(list(contractor_spend.values())) if contractor_spend else None,
        missing_amount_share=(len(rows) - len(amounts)) / len(rows),
        missing_contractor_share=sum(not row.get("contractor_key") for row in rows) / len(rows),
    )


@app.get("/entities/{entity_id}/red-flags", response_model=RedFlagResponse)
def red_flags(entity_id: str) -> RedFlagResponse:
    """Return component indicators for an entity with the required interpretation note."""
    summary = entity_summary(entity_id)
    return RedFlagResponse(
        entity_id=entity_id,
        indicators={
            "contract_count": summary.contracts,
            "hhi": summary.contractor_hhi,
            "missing_amount_share": summary.missing_amount_share,
            "missing_contractor_share": summary.missing_contractor_share,
        },
    )


@app.get("/contractors/{contractor_id}/network", response_model=NetworkResponse)
def contractor_network(
    contractor_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> NetworkResponse:
    """Return the paginated set of entities linked to a contractor pseudonym."""
    rows = [row for row in _contracts() if row.get("contractor_key") == contractor_id]
    entities = sorted({str(row.get("nit_entidad")) for row in rows if row.get("nit_entidad")})
    return NetworkResponse(
        contractor_id=contractor_id,
        entities=entities[offset:offset + limit],
        total=len(entities),
        offset=offset,
        limit=limit,
    )


@app.get("/stats/benford", response_model=BenfordResponse)
def benford_stats() -> BenfordResponse:
    """Return overall first-digit conformity metrics for loaded contract amounts."""
    values = [
        value for value in (_number(row.get("valor_del_contrato")) for row in _contracts())
        if value is not None
    ]
    metrics = benford(values)
    return BenfordResponse(
        n=int(metrics["n"]),
        chi_square=float(metrics["chi_square"]),
        p_value=float(metrics["p_value"]),
        mad=float(metrics["mad"]),
    )
