"""Opt-in production privacy scan for PostgreSQL, Neo4j and the HTTP API."""
from __future__ import annotations

import os
import re

import httpx
import pytest
from neo4j import GraphDatabase
from sqlalchemy import create_engine, text


@pytest.mark.skipif(
    not os.getenv("PRIVACY_INTEGRATION"), reason="requires running PostgreSQL, Neo4j and API"
)
def test_production_outputs_contain_no_raw_natural_person_ids() -> None:
    dsn = os.environ["POSTGRES_DSN"]
    forbidden_keys = {
        "documento_proveedor",
        "nit_del_proveedor_adjudicado",
        "documento_ordenador",
        "documento_supervisor",
    }
    engine = create_engine(dsn, future=True)
    with engine.connect() as connection:
        for dataset in ("jbjy-vk9h", "p6dx-8zbt"):
            for key in forbidden_keys:
                count = connection.execute(
                    text("select count(*) from raw.raw_records "
                         "where dataset=:dataset and payload_json::text like :pattern"),
                    {"dataset": dataset, "pattern": f"%\\\"{key}\\\"%"},
                ).scalar_one()
                assert int(count) == 0
    engine.dispose()

    base_url = os.getenv("API_BASE_URL", "http://localhost:8000")
    response = httpx.get(f"{base_url}/stats/benford", timeout=30)
    response.raise_for_status()
    serialized = response.text
    for cedula in filter(None, os.getenv("PRIVACY_RAW_CEDULAS", "").split(",")):
        assert cedula not in serialized

    driver = GraphDatabase.driver(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        auth=(os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "change-me")),
    )
    try:
        with driver.session() as session:
            ids = [record["id"] for record in session.run("MATCH (c:Contractor) RETURN c.id AS id")]
        assert all("documento" not in str(identifier).casefold() for identifier in ids)
        natural_ids = [str(identifier) for identifier in ids
                       if str(identifier).startswith("Persona natural #")]
        assert all(re.fullmatch(r"Persona natural #[0-9a-f]{8}", identifier)
                   for identifier in natural_ids)
    finally:
        driver.close()
