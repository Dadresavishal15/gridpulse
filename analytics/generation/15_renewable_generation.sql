-- How much renewable electricity was generated?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, renewable_mwh.
-- Aggregate reported generation for classified renewable fuels.
with scoped as (
    select * from gold.mart_renewable_share
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       sum(renewable_mwh) as renewable_mwh
from scoped
group by 1
order by 1;
