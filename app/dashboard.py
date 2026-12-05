"""Small local dashboard for loading status and top-level procurement signals."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from secopgraph.config import settings
from secopgraph.stats.metrics import benford

st.set_page_config(page_title="SECOP Review Signals", layout="wide")
st.title("SECOP II · procurement review signals")
st.warning(
    "A statistical red flag is a signal that deserves review. It is not evidence of corruption."
)
path = Path(settings.data_dir) / "raw" / "jbjy-vk9h.jsonl"
if path.exists():
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    df = pd.DataFrame(rows)
    st.caption(f"Loaded contracts: {len(df):,} · Region: {settings.region_department}")
    if "nombre_entidad" in df:
        entity = st.selectbox("Entity", sorted(df["nombre_entidad"].dropna().unique()))
        subset = df[df["nombre_entidad"] == entity]
        st.metric("Contracts", len(subset))
        values = pd.to_numeric(df.get("valor_del_contrato"), errors="coerce").dropna().tolist()
        st.json(benford(values))
else:
    st.info("No data loaded. Run `make backfill` after configuring .env.")
