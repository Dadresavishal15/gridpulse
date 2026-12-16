# Data dictionary

## Warehouse tables and grain

| Table | Grain and keys | Measures and fields |
| --- | --- | --- |
| dim_region | One row per EIA region code `region` (text) | Name, proxy city, IANA timezone (text), proxy latitude and longitude (degrees, double) |
| dim_datetime | One row per `observed_at` (timestamptz) | `date_utc` is a UTC date |
| dim_fuel_type | One row per fuel code (text) | Source label and nullable renewable boolean. Null denotes an unclassified fuel |
| dim_forecast_model | One row per model code | Text description of the method |
| fact_demand | Region, observed hour, actual or published forecast kind | `value_mwh` is nonnegative MWh for a one-hour interval. The EIA target has no issue time in this feed |
| fact_net_generation | Region and observed hour | Signed `value_mwh` for the reported net total |
| fact_generation | Region, observed hour and fuel code | Signed `value_mwh` by source fuel |
| fact_weather | Region and observed hour | Proxy grid temperature (°C), humidity (%), preceding hour precipitation (mm), wind at 10 m (km/h), optional preceding hour solar irradiance (W/m²), grid latitude and longitude (degrees) |
| fact_weather_demand | View with one matching weather and actual demand row per region and hour | Demand and the paired weather measures |
| fact_forecast | Region, model, issue timestamp and target timestamp | Predicted hourly MWh and validation, test or future segment. Issue time represents the last known hour |
| fact_forecast_evaluation | Region, model and issue timestamp | Segment, count of observed targets, MAE and RMSE in MWh, WAPE and MAPE in percent |
| fact_eia_benchmark | Region and first and last target timestamps in a complete window | EIA benchmark errors, sample count and temporal segment. The source's day-ahead horizons differ from the three fixed-origin project forecasts |
| forecast_selection | Region | Selected model and latest issue time |
| ingestion_batch | Extraction batch id | Dataset and source, region, backend, requested date range, UTC extraction time, received/accepted/rejected counts, state and Bronze location |
| ingestion_watermark | Backend, dataset and region | Highest end-exclusive successfully persisted UTC chunk date |
| pipeline_execution | Pipeline step run id | Step name, start and finish timestamps, status and error type |

Source facts reference the extraction batch id (text) and retain `extracted_at` (timestamptz). Energy, weather and error values use double precision. Sample and row counts are integers. Forecast and observation timestamps use UTC in storage and analytical exports.

## Gold measures

- `date_utc` groups by the date of the UTC hour ending. Local day attributes use each balancing authority's IANA timezone. Fall-back clock hours can occur twice.
- `average_mw` is the one-hour equivalent power of `demand_mwh`. Average hourly power uses the mean across observed hours. Peak power uses the maximum.
- `observed_hours` counts source hours in each UTC day. Coverage uses expected region-hours from the configured date window.
- `renewable_mwh`, `nonrenewable_mwh` and `unclassified_mwh` are separate sums. `classified_mwh` adds the first two where observed. `net_generation_mwh` comes from the source's separate net generation record.
- `renewable_share_pct` is 100 times renewable energy divided by positive classified energy, with out-of-range results left null. Aggregate energy before dividing for longer periods.
- `prediction_mwh` and `actual_mwh` join on region and target hour. `absolute_error_mwh` uses their absolute difference. `is_current_future` identifies the selected model's latest issue.
- WAPE is 100 times absolute error summed over all targets divided by summed absolute observed demand. MAPE averages per-target percentage errors across nonzero targets.
