{% snapshot snap_contracts %}

{{ config(
    target_schema='analytics',
    unique_key='contract_id',
    strategy='timestamp',
    updated_at='source_updated_at',
    invalidate_hard_deletes=True
) }}

select
  contract_id,
  entity_id,
  entity_name,
  contractor_id,
  contract_value_cop,
  signed_date,
  source_updated_at,
  procedure_type,
  contract_status,
  department
from {{ ref('stg_contracts') }}

{% endsnapshot %}
