-- How do holdout forecasts compare with observations?
-- Parameters: start inclusive, end exclusive, optional region.
-- Output: region, model, issue_at, target_at, prediction_mwh, actual_mwh, absolute_error_mwh.
-- Match the same region and target while preserving each issue timestamp.
with scoped as (
    select * from gold.mart_forecast_hourly
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
)
select region,
       model,
       issue_at,
       target_at,
       prediction_mwh,
       actual_mwh,
       absolute_error_mwh
from scoped
where segment = 'test'
order by region, model, target_at;
