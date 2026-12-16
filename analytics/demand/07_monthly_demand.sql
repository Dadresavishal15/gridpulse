-- What was each region’s monthly consumption?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, month_start, consumption_mwh, observed_hours.
-- Aggregate daily sums and sample counts.
with scoped as (
    select * from gold.mart_daily_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       date_trunc('month', date_utc::timestamp)::date as month_start,
       sum(consumption_mwh) as consumption_mwh,
       sum(observed_hours) as observed_hours
from scoped
group by 1, 2
order by 1, 2;
