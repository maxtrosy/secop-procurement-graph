{{ config(materialized='table') }}

select
  entity_id,
  max(entity_name) as entity_name,
  max(department) as department
from {{ ref('stg_contracts') }}
where entity_id is not null
group by entity_id
