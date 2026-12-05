{{ config(materialized='view') }}

select
  source_key::text as contract_id,
  coalesce(payload_json ->> 'nit_entidad', payload_json ->> 'codigo_entidad')::text as entity_id,
  payload_json ->> 'nombre_entidad' as entity_name,
  payload_json ->> 'contractor_key' as contractor_id,
  amount_cop::numeric as contract_value_cop,
  source_date as signed_date,
  source_updated_at,
  payload_json ->> 'modalidad_de_contratacion' as procedure_type,
  payload_json ->> 'estado_contrato' as contract_status,
  department
from {{ source('raw', 'raw_records') }}
where dataset = 'jbjy-vk9h'
