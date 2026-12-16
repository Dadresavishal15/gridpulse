-- How does regional load vary by season?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, season, average_mw.
-- Group local months using northern meteorological seasons.
with scoped as (
    select * from gold.mart_hourly_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       case when local_month in (12, 1, 2) then 'Winter' when local_month between 3 and 5 then 'Spring' when local_month between 6 and 8 then 'Summer' else 'Autumn' end as season,
       avg(average_mw) as average_mw
from scoped
group by 1, 2
order by 1, 2;
