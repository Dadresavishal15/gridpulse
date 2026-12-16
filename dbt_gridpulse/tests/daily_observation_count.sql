select * from {{ ref('mart_daily_demand') }} where observed_hours < 1 or observed_hours > 24
