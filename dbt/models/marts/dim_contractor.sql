{{ config(materialized='table') }}

select distinct
  contractor_id,
  case when contractor_id like 'Persona natural #%' then 'natural_person_pseudonym'
       when contractor_id like 'NIT %' then 'company'
       else 'unknown' end as contractor_type
from {{ ref('stg_contracts') }}
where contractor_id is not null
