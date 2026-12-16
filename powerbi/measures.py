"""DAX definitions and display formats for the GridPulse semantic model."""

COUNT = "#,0"
DECIMAL = "#,0.0"
PERCENT = "0.0%"
MEASURES = {
    "Observed energy (MWh)": ("demand", "SUM('demand'[demand_mwh])", COUNT),
    "Observed region-hours": ("demand", "COUNTROWS('demand')", COUNT),
    "Average demand (MW)": ("demand", "AVERAGE('demand'[average_mw])", DECIMAL),
    "Peak demand (MW)": ("demand", "MAX('demand'[average_mw])", COUNT),
    "Minimum demand (MW)": ("demand", "MIN('demand'[average_mw])", COUNT),
    "Demand volatility (MW)": (
        "demand",
        "IF(COUNTROWS('demand')>1, STDEV.S('demand'[average_mw]))",
        DECIMAL,
    ),
    "Median demand (MW)": ("demand", "MEDIAN('demand'[average_mw])", DECIMAL),
    "Demand P95 (MW)": ("demand", "PERCENTILE.INC('demand'[average_mw],0.95)", DECIMAL),
    "Weekday demand (MW)": (
        "demand",
        "CALCULATE([Average demand (MW)],'demand'[local_weekday]<6)",
        DECIMAL,
    ),
    "Weekend demand (MW)": (
        "demand",
        "CALCULATE([Average demand (MW)],'demand'[local_weekday]>=6)",
        DECIMAL,
    ),
    "Weekend demand change": (
        "demand",
        "DIVIDE([Weekend demand (MW)]-[Weekday demand (MW)],[Weekday demand (MW)])",
        PERCENT,
    ),
    "Observed days": ("daily_demand", "DISTINCTCOUNT('daily_demand'[date_utc])", COUNT),
    "Demand coverage": (
        "daily_demand",
        "DIVIDE(SUM('daily_demand'[observed_hours]), 24*COUNTROWS('calendar')*COUNTROWS('region'))",
        PERCENT,
    ),
    "Daily energy (MWh)": ("daily_demand", "SUM('daily_demand'[consumption_mwh])", COUNT),
    "Maximum regional daily energy (MWh)": (
        "daily_demand",
        "MAX('daily_demand'[consumption_mwh])",
        COUNT,
    ),
    "Year ago energy (MWh)": (
        "daily_demand",
        "CALCULATE([Daily energy (MWh)],DATEADD('calendar'[date_utc],-1,YEAR))",
        COUNT,
    ),
    "Year over year demand change": (
        "daily_demand",
        "DIVIDE([Daily energy (MWh)]-[Year ago energy (MWh)],[Year ago energy (MWh)])",
        PERCENT,
    ),
    "Net generation (MWh)": ("renewables", "SUM('renewables'[net_generation_mwh])", COUNT),
    "Renewable generation (MWh)": ("renewables", "SUM('renewables'[renewable_mwh])", COUNT),
    "Nonrenewable generation (MWh)": ("renewables", "SUM('renewables'[nonrenewable_mwh])", COUNT),
    "Unclassified generation (MWh)": ("renewables", "SUM('renewables'[unclassified_mwh])", COUNT),
    "Classified generation (MWh)": ("renewables", "SUM('renewables'[classified_mwh])", COUNT),
    "Renewable share": (
        "renewables",
        "VAR R=COALESCE([Renewable generation (MWh)],0) VAR G=[Classified generation (MWh)] RETURN IF(G>0 && R>=0 && R<=G,DIVIDE(R,G))",
        PERCENT,
    ),
    "Fuel generation (MWh)": ("generation", "SUM('generation'[value_mwh])", COUNT),
    "Solar generation (MWh)": (
        "generation",
        "CALCULATE([Fuel generation (MWh)],'fuel'[fuel] = \"SUN\")",
        COUNT,
    ),
    "Wind generation (MWh)": (
        "generation",
        "CALCULATE([Fuel generation (MWh)],'fuel'[fuel] = \"WND\")",
        COUNT,
    ),
    "Fuel types observed": ("generation", "DISTINCTCOUNT('generation'[fuel])", COUNT),
    "Average temperature (°C)": ("weather", "AVERAGE('weather'[temperature_c])", DECIMAL),
    "Maximum temperature (°C)": ("weather", "MAX('weather'[temperature_c])", DECIMAL),
    "Minimum temperature (°C)": ("weather", "MIN('weather'[temperature_c])", DECIMAL),
    "Average humidity": ("weather", "DIVIDE(AVERAGE('weather'[humidity_pct]),100)", PERCENT),
    "Average wind speed (km/h)": ("weather", "AVERAGE('weather'[wind_kmh])", DECIMAL),
    "Average solar radiation (W/m²)": ("weather", "AVERAGE('weather'[solar_wm2])", DECIMAL),
    "Rain hours": (
        "weather",
        "CALCULATE(COUNTROWS('weather'),'weather'[precipitation_mm]>0)",
        COUNT,
    ),
    "Weather paired hours": ("weather", "COUNTROWS('weather')", COUNT),
    "Weather paired load (MW)": ("weather", "AVERAGE('weather'[demand_mwh])", DECIMAL),
    "Hot-hour load (MW)": (
        "weather",
        "CALCULATE([Weather paired load (MW)],'weather'[temperature_c]>=30)",
        DECIMAL,
    ),
    "Cold-hour load (MW)": (
        "weather",
        "CALCULATE([Weather paired load (MW)],'weather'[temperature_c]<=0)",
        DECIMAL,
    ),
    "Hot paired hours": (
        "weather",
        "CALCULATE([Weather paired hours],'weather'[temperature_c]>=30)",
        COUNT,
    ),
    "Test actual load (MW)": (
        "forecasts",
        "CALCULATE(AVERAGE('forecasts'[actual_mwh]),'forecasts'[segment]=\"test\")",
        DECIMAL,
    ),
    "Test forecast load (MW)": (
        "forecasts",
        "CALCULATE(AVERAGE('forecasts'[prediction_mwh]),'forecasts'[segment]=\"test\")",
        DECIMAL,
    ),
    "Future forecast load (MW)": (
        "forecasts",
        "CALCULATE(AVERAGE('forecasts'[prediction_mwh]),'forecasts'[is_current_future]=TRUE())",
        DECIMAL,
    ),
    "Test samples": (
        "forecasts",
        "CALCULATE(COUNT('forecasts'[actual_mwh]),'forecasts'[segment]=\"test\")",
        COUNT,
    ),
    "Test MAE (MWh)": (
        "forecasts",
        "CALCULATE(AVERAGE('forecasts'[absolute_error_mwh]),'forecasts'[segment]=\"test\")",
        DECIMAL,
    ),
    "Test RMSE (MWh)": (
        "forecasts",
        "SQRT(CALCULATE(AVERAGEX(FILTER('forecasts',NOT ISBLANK('forecasts'[actual_mwh])),POWER('forecasts'[absolute_error_mwh],2)),'forecasts'[segment]=\"test\"))",
        DECIMAL,
    ),
    "Test WAPE": (
        "forecasts",
        "CALCULATE(DIVIDE(SUM('forecasts'[absolute_error_mwh]),SUMX('forecasts',ABS('forecasts'[actual_mwh]))),'forecasts'[segment]=\"test\")",
        PERCENT,
    ),
    "Validation mean WAPE": (
        "performance",
        "DIVIDE(CALCULATE(AVERAGE('performance'[wape_pct]),'performance'[segment]=\"validation\"),100)",
        PERCENT,
    ),
    "Validation windows": (
        "performance",
        "CALCULATE(COUNTROWS('performance'),'performance'[segment]=\"validation\")",
        COUNT,
    ),
    "Forecast models evaluated": ("performance", "DISTINCTCOUNT('performance'[model])", COUNT),
    "EIA paired forecast hours": ("demand", "COUNT('demand'[eia_forecast_mwh])", COUNT),
    "EIA benchmark MAE (MWh)": (
        "demand",
        "AVERAGEX(FILTER('demand', NOT ISBLANK('demand'[eia_forecast_mwh])), ABS('demand'[eia_forecast_mwh]-'demand'[demand_mwh]))",
        DECIMAL,
    ),
}

for field, label in [("temperature_c", "Temperature"), ("humidity_pct", "Humidity")]:
    x = f"'weather'[{field}]"
    y = "'weather'[demand_mwh]"
    # Pearson r uses centered cross-products and returns blank for a constant sample.
    MEASURES[f"{label} correlation"] = (
        "weather",
        f"VAR MX=AVERAGE({x}) VAR MY=AVERAGE({y}) "
        f"VAR Num=SUMX('weather',({x}-MX)*({y}-MY)) "
        f"VAR SX=SUMX('weather',POWER({x}-MX,2)) VAR SY=SUMX('weather',POWER({y}-MY,2)) "
        "RETURN DIVIDE(Num,SQRT(SX*SY))",
        "0.00",
    )
