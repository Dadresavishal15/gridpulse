-- How does demand vary by local hour?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, local_hour, average_mw, samples.
-- Group by local hour and include both fall-back observations.
with scoped as (
    select * from gold.mart_hourly_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       local_hour,
       avg(average_mw) as average_mw,
       count(*) as samples
from scoped
group by 1, 2
order by 1, 2;
