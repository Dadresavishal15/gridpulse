select * from {{ ref('int_hourly_demand') }} where eia_forecast_mwh < 0
