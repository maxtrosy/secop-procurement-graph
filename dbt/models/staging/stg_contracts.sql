{{ config(materialized='view') }}
select
  id_contrato::text as contract_id,
  nit_entidad::text as entity_id,
  contractor_key::text as contractor_id,
  nullif(valor_del_contrato::text, '')::numeric as contract_value_cop,
  nullif(fecha_de_firma::text, '')::date as signed_date,
  modalidad_de_contratacion::text as procedure_type,
  estado_contrato::text as contract_status
from raw.contracts
where id_contrato is not null
