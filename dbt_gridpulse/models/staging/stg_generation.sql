select g.region, g.observed_at, g.fuel, f.fuel_name, f.renewable, g.value_mwh
from {{ source('warehouse', 'fact_generation') }} g
join {{ source('warehouse', 'dim_fuel_type') }} f using (fuel)
