-- Is temperature associated with demand?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, pearson_r, paired_hours.
-- Measure linear association on paired observations. Season and calendar effects may confound it.
with scoped as (
    select * from gold.mart_weather_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       corr(temperature_c, demand_mwh) as pearson_r,
       count(*) as paired_hours
from scoped
group by 1
order by 1;
