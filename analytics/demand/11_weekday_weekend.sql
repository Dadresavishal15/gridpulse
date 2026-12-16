-- Does demand differ between weekdays and weekends?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, weekend, average_mw, samples.
-- Average hourly load to account for different group sizes.
with scoped as (
    select * from gold.mart_hourly_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       local_weekday >= 6 as weekend,
       avg(average_mw) as average_mw,
       count(*) as samples
from scoped
group by 1, 2
order by 1, 2;
