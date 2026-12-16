-- How much electricity demand was observed?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: consumption_mwh, observed_region_hours.
-- Sum hourly MWh and count available region-hours.
with scoped as (
    select * from gold.mart_hourly_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select sum(demand_mwh) as consumption_mwh,
       count(*) as observed_region_hours
from scoped;
