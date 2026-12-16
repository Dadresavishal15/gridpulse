-- How does demand differ between humidity bands?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, least(9, lower_humidity_pct, average_hourly_mwh, paired_hours.
-- Group humidity into ten-point bands. The final band includes 100 percent.
with scoped as (
    select * from gold.mart_weather_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       least(9,
       floor(humidity_pct / 10)::integer) * 10 as lower_humidity_pct,
       avg(demand_mwh) as average_hourly_mwh,
       count(*) as paired_hours
from scoped
group by 1, 2
order by 1, 2;
