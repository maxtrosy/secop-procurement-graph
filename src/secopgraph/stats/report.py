"""Production statistics assembled from the scrubbed warehouse payloads."""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from scipy.stats import binomtest  # type: ignore[import-untyped]

from secopgraph.ingest.warehouse import RawWarehouse
from secopgraph.stats.metrics import (
    benford,
    benjamini_hochberg,
    combined_red_flag_score,
    hhi,
)


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _year(value: Any) -> str:
    text = str(value or "")
    return text[:4] if len(text) >= 4 and text[:4].isdigit() else "unknown"


def production_report(dsn: str) -> dict[str, Any]:
    """Compute descriptive indicators and explicit non-estimability notes."""
    warehouse = RawWarehouse(dsn)
    contracts = warehouse.payload_rows("jbjy-vk9h")
    processes = warehouse.payload_rows("p6dx-8zbt")
    amounts = [
        value for value in (_number(row.get("valor_del_contrato")) for row in contracts)
        if value is not None and value > 0
    ]

    entity_year_spend: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    entity_spend: dict[str, dict[str, float]] = defaultdict(dict)
    for row in contracts:
        entity = str(row.get("nit_entidad") or "")
        contractor = str(row.get("contractor_key") or "")
        amount = _number(row.get("valor_del_contrato"))
        if not entity or not contractor or amount is None or amount <= 0:
            continue
        year = _year(row.get("fecha_de_firma"))
        key = (entity, year)
        entity_year_spend[key][contractor] = entity_year_spend[key].get(contractor, 0.0) + amount
        entity_spend[entity][contractor] = entity_spend[entity].get(contractor, 0.0) + amount
    hhis = [hhi(list(spend.values())) for spend in entity_year_spend.values()]
    hhis = [value for value in hhis if math.isfinite(value)]
    hhi_summary = {
        "n_entity_year": len(hhis),
        "min": min(hhis) if hhis else None,
        "median": sorted(hhis)[len(hhis) // 2] if hhis else None,
        "p95": sorted(hhis)[int(0.95 * (len(hhis) - 1))] if hhis else None,
        "max": max(hhis) if hhis else None,
    }

    bidder_counts: dict[str, list[int]] = defaultdict(list)
    for row in processes:
        entity = str(row.get("nit_entidad") or "")
        bidder_value = _number(row.get("proveedores_unicos_con"))
        if entity and bidder_value is not None and bidder_value >= 1:
            bidder_counts[entity].append(int(bidder_value))
    bidder_rates: dict[str, dict[str, float | int]] = {}
    p_values: list[float] = []
    p_entities: list[str] = []
    for entity, bidders in sorted(bidder_counts.items()):
        singles = sum(value == 1 for value in bidders)
        bidder_rates[entity] = {"n": len(bidders), "single_bidder": singles,
                                "rate": singles / len(bidders)}
        p_entities.append(entity)
        p_values.append(float(binomtest(singles, len(bidders), 0.5).pvalue))
    rejects = benjamini_hochberg(p_values) if p_values else []
    flagged = [entity for entity, reject in zip(p_entities, rejects, strict=True) if reject]

    indicators: dict[str, dict[str, float]] = {}
    for entity in sorted(set(entity_spend) | set(bidder_rates)):
        values: dict[str, float] = {}
        if entity in entity_spend:
            values["hhi"] = hhi(list(entity_spend[entity].values()))
        if entity in bidder_rates:
            values["single_bidder_rate"] = float(bidder_rates[entity]["rate"])
        if values:
            indicators[entity] = values

    return {
        "benford": benford(amounts),
        "bunching": {
            "estimable": False,
            "estimate": None,
            "bootstrap_ci": None,
            "reason": (
                "SECOP exports do not include entity/year legal thresholds; "
                "SMMLV is not itself a cutoff."
            ),
        },
        "hhi": hhi_summary,
        "single_bidder": {
            "entities": bidder_rates,
            "tested_entities": len(p_entities),
            "fdr_alpha": 0.05,
            "null": "single-bidder probability = 0.5 (screening reference only)",
            "flagged_after_bh": flagged,
        },
        "red_flag_scores": combined_red_flag_score(indicators),
    }
