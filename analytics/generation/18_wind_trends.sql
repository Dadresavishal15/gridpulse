-- How does daily wind generation change over time?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, date_utc, wind_mwh.
-- Sum reported hourly wind energy by UTC date.
with scoped as (
    select * from gold.int_hourly_generation
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       date_utc,
       sum(value_mwh) as wind_mwh
from scoped
where fuel = 'WND'
group by 1, 2
order by 1, 2;
