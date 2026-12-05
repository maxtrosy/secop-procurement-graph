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

The implementation milestones are present, but no production backfill has run in this workspace. The local quality gate run on 2026-12-04 passed **24 tests**, with **1 Neo4j integration test skipped** because Docker's Linux engine was unreachable. `dbt parse` also passed; `dbt build`, PostgreSQL loads, Neo4j/GDS execution and dashboard rendering were not run.

### Results from this workspace

No rows were loaded into raw, staging or marts, so loaded-row counts are **not measured**. No graph was loaded, so node and edge counts are **not measured**. No warehouse freshness, row-drift or missingness checks ran against production data, so data-quality results are **not measured**. No Benford, bunching, HHI, bidder-rate or FDR findings were generated from SECOP rows, so no entities are reported as flagged. The only data volume numbers above are source-side SoQL counts and must not be read as loaded-layer results.

The statistical implementation now includes Benford chi-square and MAD, polynomial-counterfactual bunching with bootstrap CI, HHI, single-bidder rates, Benjamini-Hochberg control, and a transparent standardized score. The API, privacy scan, dbt models/snapshot, graph loader and dashboard are covered by local tests or opt-in integration tests; they still require the services and a real backfill for data-derived results.

## Limitations

SECOP data includes revisions, missing values, potential duplicate contract records, imperfect text and amounts, and uneven process response counts. Entity budgets and the applicable legal thresholds vary; no exact procurement thresholds are asserted by this scaffold. All timestamps should be interpreted in Colombia time (UTC-5) when dates are compared. Benford conformity is not a fraud test, and concentration or bidder counts require context. Statistical signals are not proof of wrongdoing.

## Reproduce

1. Start Docker Desktop's Linux engine.
2. Copy `.env.example` to `.env` and set a private `NATURAL_PERSON_SALT` with at least 16 characters.
3. Run `./tasks.ps1 sync` and `./tasks.ps1 quality`.
4. Run `./tasks.ps1 up`, `./tasks.ps1 backfill`, `./tasks.ps1 transform`, and `./tasks.ps1 graph`.
5. Run `./tasks.ps1 api` or `./tasks.ps1 dashboard`.

The direct equivalents are `uv sync --all-groups`, `uv run ruff check .`, `uv run mypy src`, `uv run pytest`, `docker compose up -d --build`, `uv run python -m secopgraph.cli backfill`, `docker compose run --rm api dbt build --project-dir dbt --profiles-dir dbt`, and `uv run streamlit run app/dashboard.py`. Run `NEO4J_INTEGRATION=1 uv run pytest tests/test_graph.py` only when a Neo4j GDS test instance is configured.
