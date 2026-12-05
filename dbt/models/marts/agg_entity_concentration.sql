{{ config(materialized='table') }}

with contractor_spend as (
  select
    entity_id,
    extract(year from signed_date)::integer as year,
    contractor_id,
    sum(contract_value_cop) as contractor_spend
  from {{ ref('fct_contract') }}
  where entity_id is not null
    and contractor_id is not null
    and signed_date is not null
    and contract_value_cop > 0
  group by 1, 2, 3
), totals as (
  select *, sum(contractor_spend) over (partition by entity_id, year) as total_spend
  from contractor_spend
)
select
  entity_id,
  year,
  sum(power(contractor_spend / nullif(total_spend, 0), 2)) as hhi,
  sum(contractor_spend) as total_spend_cop,
  count(*) as contractor_count
from totals
group by 1, 2
