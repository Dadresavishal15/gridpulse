-- Which regions consumed the most electricity?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, consumption_mwh, observed_hours.
-- Rank by observed MWh and retain observation counts.
with scoped as (
    select * from gold.mart_daily_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       sum(consumption_mwh) as consumption_mwh,
       sum(observed_hours) as observed_hours
from scoped
group by 1
order by consumption_mwh desc;
