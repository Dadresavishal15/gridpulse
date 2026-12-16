-- Which model ranked best on validation by region?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, model, mean_wape_pct, mean_mae, validation_windows.
-- Rank on validation WAPE, then average MAE and model name.
with scoped as (
    select * from gold.mart_forecast_performance
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select distinct on (region) region,
       model,
       avg(wape_pct) as mean_wape_pct,
       avg(mae) as mean_mae,
       count(*) as validation_windows
from scoped
where segment = 'validation'
group by region, model
order by region, case when count(wape_pct) = count(*) then avg(wape_pct) end nulls last, avg(mae), model;
