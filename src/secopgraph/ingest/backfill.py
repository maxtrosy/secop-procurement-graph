"""Region-scoped backfill. Raw exports are privacy-scrubbed before they reach disk."""
from __future__ import annotations

import asyncio
import json
from datetime import UTC
from pathlib import Path
from typing import Any

from secopgraph.config import settings
from secopgraph.ingest.warehouse import RawWarehouse, source_updated_at
from secopgraph.privacy import contractor_label
from secopgraph.socrata import SocrataClient

CONTRACTS = "jbjy-vk9h"
PROCESSES = "p6dx-8zbt"
CONTRACT_COLUMNS = (
    "id_contrato,nit_entidad,nombre_entidad,departamento,ciudad,proceso_de_compra,estado_contrato,"
    "modalidad_de_contratacion,fecha_de_firma,fecha_de_inicio_del_contrato,fecha_de_fin_del_contrato,"
    "tipodocproveedor,documento_proveedor,proveedor_adjudicado,valor_del_contrato,ultima_actualizacion"
)
PROCESS_COLUMNS = (
    "id_del_proceso,nit_entidad,departamento_entidad,fecha_de_publicacion_del,"
    "fecha_de_ultima_publicaci,id_contrato,precio_base,modalidad_de_contratacion,"
    "proveedores_invitados,respuestas_al_procedimiento,conteo_de_respuestas_a_ofertas,"
    "proveedores_unicos_con,estado_del_procedimiento,adjudicado,valor_total_adjudicacion"
)


def _safe_contract(row: dict[str, Any]) -> dict[str, Any]:
    doc = row.pop("documento_proveedor", None)
    dtype = row.pop("tipodocproveedor", None)
    is_company = (dtype or "").strip().casefold() == "nit"
    row["contractor_key"] = contractor_label(dtype, str(doc) if doc is not None else None,
                                               settings.natural_person_salt)
    if not is_company:
        # SECOP's supplier display-name field can itself contain a natural person's name.
        row.pop("proveedor_adjudicado", None)
    # Contact and bank account fields are not needed for analysis and are excluded.
    for key in list(row):
        if any(term in key for term in ("cuenta", "representante_legal", "documento_ordenador",
                                        "documento_supervisor", "documento_ordenador_de_pago")):
            row.pop(key, None)
    return row


def _safe_process(row: dict[str, Any]) -> dict[str, Any]:
    """Drop awardee names and identifiers; their document type is not reliably explicit here."""
    for key in ("nombre_del_proveedor", "nit_del_proveedor_adjudicado", "codigoproveedor",
                "nombre_del_adjudicador"):
        row.pop(key, None)
    return row


async def backfill() -> dict[str, int]:
    """Load contracts and processes from START_YEAR for the configured department."""
    if len(settings.natural_person_salt) < 16:
        raise RuntimeError(
            "Set NATURAL_PERSON_SALT to at least 16 characters before ingesting data."
        )
    data_path = Path(settings.data_dir) / "raw"
    data_path.mkdir(parents=True, exist_ok=True)
    client = SocrataClient(settings.socrata_app_token, settings.socrata_page_size)
    warehouse = RawWarehouse(settings.postgres_dsn)
    contract_watermark = warehouse.watermark(CONTRACTS)
    process_watermark = warehouse.watermark(PROCESSES)
    year_clause = f"fecha_de_firma >= '{settings.start_year}-01-01T00:00:00'"
    clauses = {
        # SECOP exposes the update columns as text, so timestamp comparisons are
        # rejected by Socrata. Keep the year predicate server-side and apply the
        # strict watermark in Python below.
        CONTRACTS: f"departamento = '{settings.region_department}' AND {year_clause}",
        PROCESSES: (
            f"departamento_entidad = '{settings.region_department}' AND "
            f"fecha_de_publicacion_del >= '{settings.start_year}-01-01T00:00:00'"
        ),
    }
    watermarks = {CONTRACTS: contract_watermark, PROCESSES: process_watermark}
    columns = {CONTRACTS: CONTRACT_COLUMNS, PROCESSES: PROCESS_COLUMNS}
    order_by = {
        CONTRACTS: "ultima_actualizacion DESC" if contract_watermark else "id_contrato",
        PROCESSES: "fecha_de_ultima_publicaci DESC" if process_watermark else "id_del_proceso",
    }
    totals: dict[str, int] = {}
    for dataset, where in clauses.items():
        count = 0
        path = data_path / f"{dataset}.jsonl"
        mode = "a" if watermarks[dataset] and path.exists() else "w"
        with path.open(mode, encoding="utf-8") as out:
            async for page in client.pages(
                dataset, where, columns[dataset], order_by=order_by[dataset]
            ):
                cleaned_page = []
                watermark_boundary = False
                for row in page:
                    current_watermark = watermarks[dataset]
                    source_time = source_updated_at(row)
                    if current_watermark and source_time:
                        if source_time.tzinfo is None:
                            source_time = source_time.replace(tzinfo=UTC)
                        if current_watermark.tzinfo is None:
                            current_watermark = current_watermark.replace(tzinfo=UTC)
                        if source_time <= current_watermark:
                            watermark_boundary = True
                            continue
                    if dataset == CONTRACTS:
                        row = _safe_contract(row)
                    else:
                        row = _safe_process(row)
                    cleaned_page.append(row)
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
                    count += 1
                if cleaned_page:
                    warehouse.load(dataset, cleaned_page)
                if watermark_boundary:
                    # The page is ordered newest-first on incremental runs;
                    # older pages cannot contain records beyond the watermark.
                    break
        totals[dataset] = count
    return totals


if __name__ == "__main__":
    print(asyncio.run(backfill()))
