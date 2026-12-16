-- How do the three fuel classifications compare?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, renewable_mwh, nonrenewable_mwh, unclassified_mwh.
-- Keep unclassified generation visible.
with scoped as (
    select * from gold.mart_renewable_share
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       sum(renewable_mwh) as renewable_mwh,
       sum(nonrenewable_mwh) as nonrenewable_mwh,
       sum(unclassified_mwh) as unclassified_mwh
from scoped
group by 1
order by 1;
