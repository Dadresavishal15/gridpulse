select region, model, issue_at, (issue_at at time zone 'UTC')::date as date_utc,
       segment, samples, mae, rmse, wape_pct, mape_pct
from {{ source('warehouse', 'fact_forecast_evaluation') }}
