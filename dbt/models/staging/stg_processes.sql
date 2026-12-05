{{ config(materialized='view') }}

select
  source_key::text as process_id,
  coalesce(payload_json ->> 'nit_entidad', payload_json ->> 'codigo_entidad')::text as entity_id,
  payload_json ->> 'entidad' as entity_name,
  payload_json ->> 'id_contrato' as contract_id,
  amount_cop::numeric as base_value_cop,
  source_date as published_date,
  source_updated_at,
  payload_json ->> 'modalidad_de_contratacion' as procedure_type,
  nullif(payload_json ->> 'proveedores_unicos_con_respuestas', '')::integer as unique_bidders,
  payload_json ->> 'estado_del_procedimiento' as process_status,
  department
from {{ source('raw', 'raw_records') }}
where dataset = 'p6dx-8zbt'
