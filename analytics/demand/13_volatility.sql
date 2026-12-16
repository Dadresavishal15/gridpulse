-- How variable is hourly demand?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, stddev_mw, samples.
-- Use sample standard deviation of observed power.
with scoped as (
    select * from gold.mart_hourly_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       stddev_samp(average_mw) as stddev_mw,
       count(*) as samples
from scoped
group by 1
order by 1;
