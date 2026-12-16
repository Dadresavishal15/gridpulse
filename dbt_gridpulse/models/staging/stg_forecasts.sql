select region, model, issue_at, target_at, segment, prediction_mwh
from {{ source('warehouse', 'fact_forecast') }}
