-- How much electricity did each fuel generate?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, fuel, fuel_name, generation_mwh.
-- Sum signed hourly source energy by fuel.
with scoped as (
    select * from gold.int_hourly_generation
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       fuel,
       fuel_name,
       sum(value_mwh) as generation_mwh
from scoped
group by 1, 2, 3
order by 1, 4 desc;
