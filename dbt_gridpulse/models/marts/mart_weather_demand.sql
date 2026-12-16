select region, observed_at, date_utc, local_month, demand_mwh, temperature_c,
       humidity_pct, precipitation_mm, wind_kmh, solar_wm2
from {{ ref('int_weather_demand') }}
