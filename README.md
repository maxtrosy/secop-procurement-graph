# SECOP Procurement Graph

Privacy-aware analysis of Colombian SECOP II public procurement. The project is designed to identify statistical patterns that merit a closer look. **A red flag is a statistical signal for review, not evidence of corruption or wrongdoing. No entity or person is labeled corrupt.**

## Architecture

```mermaid
flowchart LR
  S[datos.gov.co Socrata] --> I[Python ingestion and privacy scrub]
  I --> R[Privacy-safe JSONL export]
  R --> D[dbt staging and marts]
  D --> P[(PostgreSQL analytics)]
  P --> G[Neo4j graph analytics]
  P --> A[FastAPI]
  P --> U[Streamlit]
  A --> U
  O[Airflow] --> I
  O --> D
  O --> G
```

## Data sources

- [SECOP II - Contratos Electrónicos](https://www.datos.gov.co/Gastos-Gubernamentales/SECOP-II-Contratos-Electr-nicos/jbjy-vk9h), Socrata ID `jbjy-vk9h`.
- [SECOP II - Procesos de Contratación](https://www.datos.gov.co/w/p6dx-8zbt), Socrata ID `p6dx-8zbt`.
- Data is provided by Colombia Compra Eficiente through Colombia's open data portal. Consult the portal terms of use before redistribution.

Schema metadata was queried from `/api/views/{id}.json` on 2026-12-04. Available contract updates use `ultima_actualizacion`; signed date is `fecha_de_firma`; amount is `valor_del_contrato`. Process publication dates are `fecha_de_publicacion_del` and the last publication field is `fecha_de_ultima_publicaci`. Process responses include `proveedores_unicos_con_respuestas`, which is a response count proxy and not always equivalent to bidders.

The committed [SMMLV reference](dbt/seeds/smmlv.csv) records annual national monthly minimum wages for 2019–2026. These values are not procedure cutoffs. Sources include [Función Pública's decree index](https://www1.funcionpublica.gov.co/web/eva/decretos_salariales), [Decreto 2292 de 2023](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=227530), and [Decreto 1572 de 2024](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=257156). The 2026 row reflects [Decreto 159 de 2026](https://www.cancilleria.gov.co/normograma/compilacion/docs/decreto_0159_2026.htm), a transitory decree after the earlier 2026 decree was suspended; recheck its status before use. Exact minimum/lesser-amount thresholds require the contracting entity's applicable annual budget and rules.

A direct SoQL count query on 2026-12-04 for `departamento = 'Atlántico'` and contract signature dates from 2019 returned 188,813 contract rows; the equivalent process department/publication-date filter returned 220,657 process rows. These are source-side counts only; neither dataset has been downloaded or loaded into a warehouse in this workspace.

## Run

Requires Docker Desktop for the services and `uv` with Python 3.12. Copy `.env.example` to `.env`, set a private `NATURAL_PERSON_SALT`, then run on Windows with PowerShell:

```sh
./tasks.ps1 sync
./tasks.ps1 quality
./tasks.ps1 up
./tasks.ps1 backfill
./tasks.ps1 transform
./tasks.ps1 graph
./tasks.ps1 api
./tasks.ps1 dashboard
```

The equivalent direct commands are `uv sync --all-groups`, `uv run ruff check .`, `uv run mypy src`, `uv run pytest`, and `docker compose ...`. `make` is not required.

The default filter is Atlántico from 2019 onward. Raw downloads stay under ignored `data/`; natural-person IDs are HMAC-pseudonymized before writing. Do not publish the salt.

## Current implementation status

The repository is an initial scaffold. No backfill has been run in this workspace, so it has no real row counts, graph results, quality findings, or statistical results to report. In particular, the threshold bunching model, robust CDC upsert, complete dbt marts/snapshots, Neo4j graph loading, quality checks, and endpoint test suite remain to be implemented. Metrics must not be inferred from this README. The current statistical module provides first-digit Benford, HHI, Benjamini-Hochberg, and a descriptive threshold-window ratio only; the ratio is not the requested bunching estimator.

## Limitations

SECOP data includes revisions, missing values, potential duplicate contract records, imperfect text and amounts, and uneven process response counts. Entity budgets and the applicable legal thresholds vary; no exact procurement thresholds are asserted by this scaffold. All timestamps should be interpreted in Colombia time (UTC-5) when dates are compared. Benford conformity is not a fraud test, and concentration or bidder counts require context. Statistical signals are not proof of wrongdoing.

## Next steps

Implement the month-partitioned audited warehouse load, CDC/upsert, dbt snapshots and marts, verified annual SMMLV and entity-specific threshold reference, full GDS graph workflow, confidence-interval bunching estimator, FDR reporting, API pagination, and integration/fixture CI before making data-derived claims.
