{{ config(materialized='table') }}

select *
from {{ ref('stg_processes') }}
where process_id is not null
