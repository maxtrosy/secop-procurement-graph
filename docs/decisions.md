# Decisions

## ADR 1: PostgreSQL plus Neo4j

PostgreSQL supports auditable raw loads, SQL transformations and statistics. Neo4j is reserved for relationship traversal and graph algorithms. Both stores are loaded by the CLI and the daily DAG; row and node counts are in the README.

## ADR 2: Airflow orchestration

Airflow is selected to match the requested scheduled DAG and familiar operator ecosystem. A LocalExecutor installation is suitable for the small, single-laptop prototype, not production scale.

## ADR 3: dbt snapshots

`dbt/snapshots/snap_contracts.sql` keeps contract revisions as SCD Type 2, keyed by `contract_id` and driven by the source update timestamp. The measured run holds one snapshot (188,813 rows), so it has not captured revisions yet; that needs later loads.

## ADR 4: Natural-person privacy

Natural-person document identifiers are HMAC-SHA256 pseudonymized with a private environment salt before writing exports. Cleartext names/contact/bank fields are discarded. A stable pseudonym remains personal data in some contexts and must be protected. Company NITs and public-entity identifiers are retained for analysis.

## ADR 5: Threshold approximation

No legal procedure threshold is hardcoded. Exact minimum/lesser amount limits depend on entity budget and applicable law. The scaffold must join verified annual SMMLV and entity budget data before estimating bunching; otherwise it reports no threshold analysis.

The committed `dbt/seeds/smmlv.csv` is an annual national SMMLV reference only. It is not a procedure threshold. Values are based on the corresponding annual decrees: [2019, Decreto 2451 de 2018](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=89971), [2024, Decreto 2292 de 2023](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=227530), [2025, Decreto 1572 de 2024](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=257156), and [official annual decree index](https://www1.funcionpublica.gov.co/web/eva/decretos_salariales). For 2026 the table records COP 1,750,905 under [Decreto 159 de 2026](https://www.cancilleria.gov.co/normograma/compilacion/docs/decreto_0159_2026.htm), a transitory decree issued after the prior 2026 decree was suspended. Recheck legal status before using the annual reference. Procurement thresholds still require budget and applicable-rule evidence for each entity/year.
