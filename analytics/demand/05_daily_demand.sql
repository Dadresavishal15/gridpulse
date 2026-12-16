-- What was each region’s daily consumption?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, date_utc, consumption_mwh, observed_hours.
-- Show observed hours alongside UTC daily sums.
with scoped as (
    select * from gold.mart_daily_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       date_utc,
       consumption_mwh,
       observed_hours
from scoped
order by 1, 2;
