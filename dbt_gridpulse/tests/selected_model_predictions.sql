select s.region, s.model
from {{ source('warehouse', 'forecast_selection') }} s
left join {{ ref('stg_forecasts') }} f on s.region = f.region and s.model = f.model
    and f.segment = 'future' and f.issue_at = s.selected_at
group by 1, 2 having count(f.target_at) <> 168
