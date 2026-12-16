-- What portion of classified generation was renewable?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, renewable_mwh, classified_mwh, renewable_share_pct.
-- Compute the ratio from energy totals and exclude unknown fuels.
with scoped as (
    select * from gold.mart_renewable_share
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       sum(renewable_mwh) as renewable_mwh,
       sum(classified_mwh) as classified_mwh,
       case when sum(classified_mwh) > 0 and coalesce(sum(renewable_mwh), 0) between 0 and sum(classified_mwh) then 100 * coalesce(sum(renewable_mwh), 0) / sum(classified_mwh) end as renewable_share_pct
from scoped
group by 1
order by 1;
