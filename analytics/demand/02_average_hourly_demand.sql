-- What was the average hourly demand by region?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, average_mw.
-- Average the hourly power equivalents.
with scoped as (
    select * from gold.mart_hourly_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       avg(average_mw) as average_mw
from scoped
group by 1
order by 1;
