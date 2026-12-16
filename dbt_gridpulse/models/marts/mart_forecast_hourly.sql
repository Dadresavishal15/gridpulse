select f.region, f.model, f.issue_at, f.target_at, f.segment,
       (f.target_at at time zone 'UTC')::date as date_utc,
       f.prediction_mwh, d.demand_mwh as actual_mwh,
       abs(f.prediction_mwh - d.demand_mwh) as absolute_error_mwh,
       coalesce(f.segment = 'future' and f.issue_at = s.selected_at and f.model = s.model
                and d.demand_mwh is null, false)
           as is_current_future
from {{ ref('stg_forecasts') }} f
left join {{ ref('int_hourly_demand') }} d
    on f.region = d.region and f.target_at = d.observed_at
left join {{ source('warehouse', 'forecast_selection') }} s on f.region = s.region
