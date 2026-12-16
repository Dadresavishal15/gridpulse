-- How do model errors vary by region?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, model, samples, mae, wape_pct.
-- Show absolute errors and scale-adjusted WAPE.
with scoped as (
    select * from gold.mart_forecast_hourly
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       model,
       count(*) as samples,
       avg(absolute_error_mwh) as mae,
       100 * sum(absolute_error_mwh) / nullif(sum(abs(actual_mwh)), 0) as wape_pct
from scoped
where segment = 'test' and actual_mwh is not null
group by 1, 2
order by 1, 2;
