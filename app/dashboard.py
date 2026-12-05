"""Streamlit review dashboard with a persistent statistical-signal disclaimer."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from secopgraph.config import settings
from secopgraph.stats.metrics import benford, hhi

DISCLAIMER = "A red flag is a statistical signal for review, not evidence of wrongdoing."


def _read_rows(filename: str) -> list[dict[str, Any]]:
    path = Path(settings.data_dir) / "raw" / filename
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _network_dot(entity_rows: pd.DataFrame, entity: str) -> str:
    lines = ["graph procurement {", '  graph [overlap=false];', f'  "{entity}" [shape=box];']
    for contractor in entity_rows["contractor_key"].dropna().unique():
        safe = str(contractor).replace('"', "'")
        lines.append(f'  "{safe}" [shape=ellipse];')
        lines.append(f'  "{entity}" -- "{safe}";')
    return "\n".join(lines + ["}"])


st.set_page_config(page_title="SECOP Review Signals", layout="wide")
st.title("SECOP II · procurement review signals")
# This warning is deliberately rendered before data loading and every conditional branch.
st.warning(DISCLAIMER)
st.caption(f"Configured region: {settings.region_department} · from {settings.start_year}")

contract_rows = _read_rows("jbjy-vk9h.jsonl")
process_rows = _read_rows("p6dx-8zbt.jsonl")
if not contract_rows:
    st.info("No contract export is loaded. Configure .env and run the backfill task.")
else:
    contracts = pd.DataFrame(contract_rows)
    contracts["amount"] = pd.to_numeric(contracts.get("valor_del_contrato"), errors="coerce")
    entities = (
        sorted(contracts["nombre_entidad"].dropna().unique())
        if "nombre_entidad" in contracts else []
    )
    search = st.text_input("Search entity")
    matches = [
        entity for entity in entities if not search or search.casefold() in entity.casefold()
    ]
    if matches:
        entity = st.selectbox("Entity", matches)
        subset = contracts[contracts["nombre_entidad"] == entity]
        spend = subset.groupby("contractor_key", dropna=True)["amount"].sum()
        summary, flags = st.columns(2)
        with summary:
            st.subheader("Summary")
            st.metric("Contracts", len(subset))
            st.metric("Total value (COP)", f"{subset['amount'].sum():,.0f}")
            st.metric("Contractor HHI", f"{hhi(spend.tolist()):.4f}")
        with flags:
            st.subheader("Red-flag breakdown")
            values = subset["amount"].dropna().tolist()
            st.json(
                {"benford": benford(values), "hhi": hhi(spend.tolist()),
                 "disclaimer": DISCLAIMER}
            )

        st.subheader("Entity / contractor network")
        if "contractor_key" in subset:
            st.graphviz_chart(_network_dot(subset, entity), use_container_width=True)

    st.subheader("Benford first digits")
    amounts = contracts["amount"].dropna()
    if not amounts.empty:
        digits = amounts.astype(str).str.replace(r"^0+\.?", "", regex=True).str[0]
        chart = digits.value_counts().reindex([str(i) for i in range(1, 10)], fill_value=0)
        st.bar_chart(chart)

    st.subheader("Concentration distribution")
    concentration = contracts.groupby("nombre_entidad", dropna=True).apply(
        lambda frame: hhi(frame.groupby("contractor_key", dropna=True)["amount"].sum().tolist()),
        include_groups=False,
    ).dropna()
    st.bar_chart(concentration.sort_values(ascending=False).head(20))

    st.subheader("Data quality")
    quality = {
        "contract_rows_in_export": len(contracts),
        "process_rows_in_export": len(process_rows),
        "missing_amount_share": float(contracts["amount"].isna().mean()),
        "missing_contractor_share": float(contracts["contractor_key"].isna().mean())
        if "contractor_key" in contracts else 1.0,
        "warehouse_load_audit": "not available in dashboard-only export mode",
    }
    st.json(quality)
