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

Schema metadata was queried from `/api/views/{id}.json` on 2026-12-04. Available contract updates use `ultima_actualizacion`; signed date is `fecha_de_firma`; amount is `valor_del_contrato`. Process publication dates are `fecha_de_publicacion_del` and the last publication field is `fecha_de_ultima_publicaci`. The process response field is `proveedores_unicos_con`; it is a response-count proxy and not always equivalent to qualified bidders.

The committed [SMMLV reference](dbt/seeds/smmlv.csv) records annual national monthly minimum wages for 2019–2026. These values are not procedure cutoffs. Sources include [Función Pública's decree index](https://www1.funcionpublica.gov.co/web/eva/decretos_salariales), [Decreto 2292 de 2023](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=227530), and [Decreto 1572 de 2024](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=257156). The 2026 row reflects [Decreto 159 de 2026](https://www.cancilleria.gov.co/normograma/compilacion/docs/decreto_0159_2026.htm), a transitory decree after the earlier 2026 decree was suspended; recheck its status before use. Exact minimum/lesser-amount thresholds require the contracting entity's applicable annual budget and rules.

A direct SoQL count query on 2026-12-04 for `departamento = 'Atlántico'` and contract signature dates from 2019 returned 188,813 contract rows. The load fetched 9,969 process rows; repeated `id_del_proceso` values collapsed to 1,424 warehouse keys by the idempotent upsert.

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

## Results from the reproducible run (2026-12-05)

The quality gate passed **22 tests** with **2 opt-in integration tests skipped** (Neo4j merge and the production privacy scan). Docker Desktop, PostgreSQL, Neo4j/GDS, Airflow, the API and Streamlit services were running.

| Layer | Rows |
| --- | ---: |
| raw contracts (`jbjy-vk9h`) | 188,813 |
| raw processes (`p6dx-8zbt`) | 1,424 |
| `stg_contracts` / `fct_contract` | 188,813 |
| `stg_processes` / `fct_process` | 1,424 |
| `dim_entity` / `dim_contractor` / `dim_date` | 140 / 50,235 / 2,380 |
| `agg_entity_concentration` | 516 |
| `snap_contracts` (SCD2) | 188,813 |

Neo4j contains **50,375 nodes** and **188,813 `AWARDED` edges**. GDS wrote **50,375 PageRank**, **50,375 Louvain**, and **1,018 Node Similarity** rows to `analytics.graph_results`.

Data-quality checks found zero missing amounts and zero missing departments in both raw datasets. The audit totals are 188,813 contract rows (38 runs) and 1,431 process rows across 8 runs (1,424 inserted and 7 updated); the second load left the warehouse at 190,237 rows.

Statistical outputs are descriptive review signals:

- Benford: n=188,216 positive amounts, chi-square=2,210.9423, p<0.001 (reported by SciPy as 0.0), MAD=0.009461.
- HHI across 516 entity-years: min=0.001049, median=0.179105, p95=1.000000, max=1.000000.
- Single-bidder proxy: 61 entities tested; 8 entities rejected the 0.5 reference null after Benjamini-Hochberg FDR at α=0.05 (`800130653`, `800141257`, `800141653`, `890102006`, `890102472`, `899999034`, `8999992392`, `900263078`).
- Bunching below legal thresholds is **not estimable**: the exports do not contain entity/year legal thresholds, and SMMLV is a reference seed rather than a cutoff. No estimate or confidence interval is invented.

Plots generated from these results are in [`docs/img/benford.svg`](docs/img/benford.svg) and [`docs/img/hhi_summary.svg`](docs/img/hhi_summary.svg). A red flag is not evidence of wrongdoing.

## Limitations

SECOP data includes revisions, missing values, potential duplicate contract records, imperfect text and amounts, and uneven process response counts. Entity budgets and the applicable legal thresholds vary; no exact procurement thresholds are asserted by this scaffold. All timestamps should be interpreted in Colombia time (UTC-5) when dates are compared. Benford conformity is not a fraud test, and concentration or bidder counts require context. Statistical signals are not proof of wrongdoing.

The process source repeats `id_del_proceso`, so raw source rows and unique warehouse keys differ. Socrata watermark columns are text; incremental runs order newest-first and apply the strict watermark client-side. dbt emits a non-fatal timestamp-type warning for the snapshot, and Neo4j emits a non-fatal GDS deprecation warning when dropping the projected graph. API availability and rate limits remain external dependencies.

## Reproduce

1. Start Docker Desktop's Linux engine (`docker info` must succeed).
2. Copy `.env.example` to `.env` and set a private `NATURAL_PERSON_SALT` with at least 16 characters.
3. Run `./tasks.ps1 sync` and `./tasks.ps1 quality`.
4. Run `./tasks.ps1 up`, `./tasks.ps1 backfill`, `./tasks.ps1 transform`, `./tasks.ps1 graph`, and `docker compose run --rm api python -m secopgraph.cli stats`.
5. Run `./tasks.ps1 api` or `./tasks.ps1 dashboard`.

The direct equivalents are `uv sync --all-groups`, `uv run ruff check .`, `uv run mypy src`, `uv run pytest`, `docker compose up -d --build`, `docker compose run --rm api python -m secopgraph.cli backfill`, `docker compose run --rm api dbt build --project-dir dbt --profiles-dir dbt`, `docker compose run --rm api python -m secopgraph.cli graph`, `docker compose run --rm api python -m secopgraph.cli checks`, `docker compose run --rm api python -m secopgraph.cli stats`, and `uv run streamlit run app/dashboard.py`. Run `NEO4J_INTEGRATION=1 uv run pytest tests/test_graph.py` only when a Neo4j GDS test instance is configured.
