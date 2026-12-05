# Data dictionary and source notes

Metadata was inspected from the live Socrata views `jbjy-vk9h` and `p6dx-8zbt` on 2026-12-04. Dataset rows and schemas can change; re-check metadata before each schema-sensitive release.

- Contracts dataset page and API view: [jbjy-vk9h](https://www.datos.gov.co/Gastos-Gubernamentales/SECOP-II-Contratos-Electr-nicos/jbjy-vk9h), [metadata JSON](https://www.datos.gov.co/api/views/jbjy-vk9h.json).
- Processes dataset page and API view: [p6dx-8zbt](https://www.datos.gov.co/w/p6dx-8zbt), [metadata JSON](https://www.datos.gov.co/api/views/p6dx-8zbt.json).
- Annual SMMLV references are in `dbt/seeds/smmlv.csv`; they are not entity-specific procedure thresholds.
- Official decree reference: [Función Pública annual salary decree index](https://www1.funcionpublica.gov.co/web/eva/decretos_salariales).

## Contracts (`jbjy-vk9h`)

Name: **SECOP II - Contratos Electrónicos**. Useful live fields: `id_contrato` (text key candidate), `nit_entidad` (numeric entity identifier), `nombre_entidad`, `departamento`, `ciudad`, `proceso_de_compra`, `estado_contrato`, `tipodocproveedor`, `documento_proveedor`, `proveedor_adjudicado`, `valor_del_contrato` (number/COP assumption requiring value validation), `fecha_de_firma`, `fecha_de_inicio_del_contrato`, `fecha_de_fin_del_contrato`, `modalidad_de_contratacion`, `ultima_actualizacion` (calendar date watermark), `codigo_entidad`, `codigo_proveedor`.

`documento_proveedor` can identify a natural person and must never be persisted in cleartext. `tipodocproveedor` distinguishes document types, but the mapping needs validation. Contract lifecycle state and amounts can change; `id_contrato` is only a candidate natural key pending uniqueness checks. The dataset contains many additional personal, banking and operational columns, which should be excluded.

The current contract request selects only: `id_contrato`, `nit_entidad`, `nombre_entidad`, `departamento`, `ciudad`, `proceso_de_compra`, `estado_contrato`, `modalidad_de_contratacion`, `fecha_de_firma`, `fecha_de_inicio_del_contrato`, `fecha_de_fin_del_contrato`, `tipodocproveedor`, `documento_proveedor`, `proveedor_adjudicado`, `valor_del_contrato`, and `ultima_actualizacion`. The latter two contractor fields are used only transiently for type-aware pseudonymization; they are never both retained for natural persons.

## Processes (`p6dx-8zbt`)

Name: **SECOP II - Procesos de Contratación**. Useful fields: `id_del_proceso`, `nit_entidad` (text), `departamento_entidad`, `id_contrato`, `fecha_de_publicacion_del`, `fecha_de_ultima_publicaci`, `precio_base` (number), `modalidad_de_contratacion`, `proveedores_invitados`, `respuestas_al_procedimiento`, `respuestas_externas`, `conteo_de_respuestas_a_ofertas`, `proveedores_unicos_con_respuestas`, `estado_del_procedimiento`, `adjudicado`, `valor_total_adjudicacion`, `nit_del_proveedor_adjudicado`.

Response counts are not guaranteed to equal qualified bids. Joining process and contract records requires validating their identifiers and cardinality. Dataset schemas are live and may gain or rename fields.

The current process request selects only: `id_del_proceso`, `nit_entidad`, `departamento_entidad`, `fecha_de_publicacion_del`, `fecha_de_ultima_publicaci`, `id_contrato`, `precio_base`, `modalidad_de_contratacion`, `proveedores_invitados`, `respuestas_al_procedimiento`, `conteo_de_respuestas_a_ofertas`, `proveedores_unicos_con_respuestas`, `estado_del_procedimiento`, `adjudicado`, and `valor_total_adjudicacion`. Supplier names and awardee identifiers are not selected.

## Quirks and conventions

- API pagination uses SoQL ordering by `:id`; production ingestion still needs month partitions, stable source keys, watermark overlap and upsert semantics.
- Requests filter the text department value and date from 2019. Accent/casing variants and boundary completeness should be checked.
- Date columns are calendar dates (not instants); where timestamps occur, Colombia is UTC-5. Do not shift date-only fields as though they were UTC instants.
- Amount fields are numeric in metadata. Confirm currency and amendment semantics from sample records before treating every value as nominal COP.
- Duplicate rows, amendments, missing contractor IDs/amounts, and inconsistent entity names need measured quality checks. No counts have been measured because no backfill has run.
- Natural-person IDs are transformed before local JSONL writes. The exported row has `contractor_key`; it omits document value and type.
