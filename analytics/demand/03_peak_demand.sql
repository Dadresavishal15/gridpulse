-- When did each region reach peak load?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, observed_at, peak_mw.
-- Choose the earliest timestamp in a tie.
with scoped as (
    select * from gold.mart_hourly_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select distinct on (region) region,
       observed_at,
       average_mw as peak_mw
from scoped
order by region, average_mw desc, observed_at;
