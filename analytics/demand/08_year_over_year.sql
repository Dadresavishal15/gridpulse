-- How did average load change versus the same UTC date window one year earlier?
-- Parameters: start date inclusive, end date exclusive, optional region.
-- Output: region, month_start, mean_mw, prior_mean_mw, change_pct.
-- Restrict both windows before aggregating. Hourly means account for month length but do not correct for missing data.
with periods as (
    select region, date_trunc('month', date_utc::timestamp) as month_start,
           sum(consumption_mwh) / nullif(sum(observed_hours), 0) as mean_mw,
           'current' as period
    from gold.mart_daily_demand
    where date_utc >= %(start)s and date_utc < %(end)s
      and (%(region)s::text is null or region = %(region)s::text)
    group by 1, 2

    union all

    select region, date_trunc('month', date_utc::timestamp) + interval '1 year' as month_start,
           sum(consumption_mwh) / nullif(sum(observed_hours), 0) as mean_mw,
           'previous' as period
    from gold.mart_daily_demand
    where date_utc >= (%(start)s::date - interval '1 year')::date
      and date_utc < (%(end)s::date - interval '1 year')::date
      and (%(region)s::text is null or region = %(region)s::text)
    group by 1, 2
)
select current_period.region, current_period.month_start, current_period.mean_mw,
       previous_period.mean_mw as prior_mean_mw,
       100 * (current_period.mean_mw - previous_period.mean_mw)
           / nullif(previous_period.mean_mw, 0) as change_pct
from periods current_period
join periods previous_period using (region, month_start)
where current_period.period = 'current' and previous_period.period = 'previous'
order by 1, 2;
