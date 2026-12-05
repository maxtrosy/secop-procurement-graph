{{ config(materialized='table') }}

select distinct
  signed_date as date_day,
  extract(year from signed_date)::integer as year,
  extract(month from signed_date)::integer as month,
  extract(quarter from signed_date)::integer as quarter
from {{ ref('stg_contracts') }}
where signed_date is not null
