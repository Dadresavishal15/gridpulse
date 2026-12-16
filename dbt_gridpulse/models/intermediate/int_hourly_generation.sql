select g.region, g.observed_at, g.fuel, g.fuel_name, g.renewable, g.value_mwh,
       (g.observed_at at time zone 'UTC')::date as date_utc
from {{ ref('stg_generation') }} g
