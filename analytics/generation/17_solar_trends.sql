-- How does daily solar generation change over time?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, date_utc, solar_mwh.
-- Sum reported hourly solar energy by UTC date.
with scoped as (
    select * from gold.int_hourly_generation
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       date_utc,
       sum(value_mwh) as solar_mwh
from scoped
where fuel = 'SUN'
group by 1, 2
order by 1, 2;
