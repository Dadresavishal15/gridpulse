select region, observed_at, kind, value_mwh, extracted_at
from {{ source('warehouse', 'fact_demand') }}
