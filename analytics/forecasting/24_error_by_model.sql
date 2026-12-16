-- How do models compare on test data?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: model, samples, mae, rmse, wape_pct.
-- Compute pooled errors from the same test targets.
with scoped as (
    select * from gold.mart_forecast_hourly
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select model,
       count(*) as samples,
       avg(absolute_error_mwh) as mae,
       sqrt(avg(power(absolute_error_mwh, 2))) as rmse,
       100 * sum(absolute_error_mwh) / nullif(sum(abs(actual_mwh)), 0) as wape_pct
from scoped
where segment = 'test' and actual_mwh is not null
group by 1
order by wape_pct nulls last, mae;
