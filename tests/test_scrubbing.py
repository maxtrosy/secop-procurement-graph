"""Scan row-level exports for natural-person raw document values."""
from secopgraph.ingest.backfill import _safe_contract, _safe_process


def test_contract_export_scrubs_natural_person_id_and_name() -> None:
    raw_id = "123456789"
    row = {"documento_proveedor": raw_id, "tipodocproveedor": "CC",
           "proveedor_adjudicado": "Nombre Apellido", "id_contrato": "C1"}
    cleaned = _safe_contract(row)
    serialized = repr(cleaned)
    assert raw_id not in serialized
    assert "Nombre Apellido" not in serialized
    assert cleaned["contractor_key"].startswith("Persona natural #")


def test_process_export_drops_supplier_identity() -> None:
    cleaned = _safe_process(
        {
            "nombre_del_proveedor": "Persona",
            "nit_del_proveedor_adjudicado": "123",
            "id_del_proceso": "P1",
        }
    )
    assert cleaned == {"id_del_proceso": "P1"}
