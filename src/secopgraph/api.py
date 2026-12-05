"""Read-only API over the latest privacy-scrubbed raw export."""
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
app = FastAPI(title="SECOP Procurement Review Signals", version="0.1.0",
              description=DISCLAIMER)


class EntitySummary(BaseModel):
    entity_id: str
    contracts: int
    total_value_cop: float
    contractor_hhi: float | None
    disclaimer: str = DISCLAIMER


def _contracts() -> list[dict[str, Any]]:
    path = Path(settings.data_dir) / "raw" / "jbjy-vk9h.jsonl"
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "disclaimer": DISCLAIMER}


@app.get("/entities/{entity_id}/summary", response_model=EntitySummary)
def entity_summary(entity_id: str) -> EntitySummary:
    rows = [r for r in _contracts() if str(r.get("nit_entidad")) == entity_id]
    if not rows:
        raise HTTPException(404, "Entity not found in loaded region data")
    amounts = [float(r["valor_del_contrato"]) for r in rows if r.get("valor_del_contrato")]
    spend: dict[str, float] = {}
    for row in rows:
        key = row.get("contractor_key") or "missing"
        spend[key] = spend.get(key, 0) + float(row.get("valor_del_contrato") or 0)
    return EntitySummary(entity_id=entity_id, contracts=len(rows), total_value_cop=sum(amounts),
                         contractor_hhi=hhi(list(spend.values())))


@app.get("/entities/{entity_id}/red-flags")
def red_flags(entity_id: str) -> dict[str, Any]:
    summary = entity_summary(entity_id)
    return {"entity_id": entity_id, "contract_count": summary.contracts,
            "hhi": summary.contractor_hhi, "disclaimer": DISCLAIMER}


@app.get("/contractors/{contractor_id}/network")
def contractor_network(contractor_id: str, limit: int = Query(100, ge=1, le=500)) -> dict[str, Any]:
    rows = [r for r in _contracts() if r.get("contractor_key") == contractor_id][:limit]
    return {"contractor_id": contractor_id,
            "entities": sorted({str(r.get("nit_entidad")) for r in rows}),
            "contracts": len(rows), "disclaimer": DISCLAIMER}


@app.get("/stats/benford")
def benford_stats() -> dict[str, Any]:
    values = [float(r["valor_del_contrato"]) for r in _contracts()
              if r.get("valor_del_contrato") is not None]
    return {**benford(values), "disclaimer": DISCLAIMER}
