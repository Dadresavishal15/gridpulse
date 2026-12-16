-- How high was demand during hot hours?
-- Parameters: start inclusive, end exclusive, optional region, hot_c threshold.
-- Output: region, hot_hours, average_hourly_mwh, peak_hourly_mwh.
-- Filter hourly observations using the Celsius threshold.
with scoped as (
    select * from gold.mart_weather_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       count(*) as hot_hours,
       avg(demand_mwh) as average_hourly_mwh,
       max(demand_mwh) as peak_hourly_mwh
from scoped
where temperature_c >= %(hot_c)s
group by 1
order by 1;
