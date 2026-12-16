select * from {{ ref('mart_forecast_performance') }} where samples <> 168 or rmse + 0.000001 < mae
