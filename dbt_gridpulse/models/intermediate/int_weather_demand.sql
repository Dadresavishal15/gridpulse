select d.region, d.observed_at, d.date_utc, d.local_month, d.demand_mwh,
       w.temperature_c, w.humidity_pct, w.precipitation_mm, w.wind_kmh, w.solar_wm2
from {{ ref('int_hourly_demand') }} d
join {{ ref('stg_weather') }} w using (region, observed_at)
