select region, observed_at, temperature_c, humidity_pct, precipitation_mm,
       wind_kmh, solar_wm2, latitude, longitude, extracted_at
from {{ source('warehouse', 'fact_weather') }}
