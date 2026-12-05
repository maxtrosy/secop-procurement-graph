{{ config(materialized='table') }}

select *
from {{ ref('stg_contracts') }}
where contract_id is not null
