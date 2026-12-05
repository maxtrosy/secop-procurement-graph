"""SQLite fixture tests for raw load idempotency and watermarks."""
from datetime import UTC, datetime

from secopgraph.ingest.warehouse import RawWarehouse


def test_load_twice_is_idempotent_and_updates_existing_record() -> None:
    warehouse = RawWarehouse("sqlite+pysqlite:///:memory:")
    original = {
        "id_contrato": "C-1",
        "departamento": "Atlántico",
        "fecha_de_firma": "2024-01-02",
        "ultima_actualizacion": "2024-01-03T00:00:00+00:00",
        "valor_del_contrato": 100,
        "contractor_key": "NIT 9001",
    }
    first = warehouse.load("jbjy-vk9h", [original])
    second = warehouse.load("jbjy-vk9h", [original])

    assert first.inserted == 1
    assert first.updated == 0
    assert second.inserted == 0
    assert second.updated == 1
    assert warehouse.count("jbjy-vk9h") == 1

    updated = {**original, "valor_del_contrato": 175,
               "ultima_actualizacion": "2024-02-01T00:00:00+00:00"}
    result = warehouse.load("jbjy-vk9h", [updated])
    assert result.inserted == 0
    assert result.updated == 1
    assert warehouse.count("jbjy-vk9h") == 1
    assert warehouse.watermark("jbjy-vk9h") == datetime(2024, 2, 1, tzinfo=UTC)


def test_load_audit_records_each_run() -> None:
    warehouse = RawWarehouse("sqlite+pysqlite:///:memory:")
    warehouse.load("p6dx-8zbt", [{"id_del_proceso": "P-1", "precio_base": 10}])
    with warehouse.engine.connect() as connection:
        rows = connection.exec_driver_sql("select dataset, rows, status from load_audit").all()
    assert rows == [("p6dx-8zbt", 1, "success")]
