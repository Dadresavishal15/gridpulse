select region, observed_at, date_utc, local_hour, local_weekday, local_month,
       demand_mwh, average_mw, eia_forecast_mwh
from {{ ref('int_hourly_demand') }}
