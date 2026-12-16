select e.region, e.model, e.issue_at
from {{ ref('mart_forecast_performance') }} e
left join {{ ref('mart_forecast_hourly') }} f using (region, model, issue_at, segment)
group by 1, 2, 3, e.samples having count(f.actual_mwh) <> e.samples
