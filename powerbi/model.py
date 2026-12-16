"""Build the ten-table Tabular semantic model and its Power Query partitions."""

from measures import MEASURES

TABLES = {
    "region": ("warehouse.dim_region", "region name city timezone latitude:n longitude:n"),
    "calendar": ("warehouse.dim_calendar", "date_utc:d"),
    "demand": (
        "gold.mart_hourly_demand",
        "region observed_at:t date_utc:d local_hour:i local_weekday:i local_month:i "
        "demand_mwh:n average_mw:n eia_forecast_mwh:n",
    ),
    "daily_demand": (
        "gold.mart_daily_demand",
        "region date_utc:d consumption_mwh:n average_mw:n peak_mw:n minimum_mw:n observed_hours:i",
    ),
    "generation": (
        "gold.int_hourly_generation",
        "region observed_at:t date_utc:d fuel fuel_name renewable:b value_mwh:n",
    ),
    "renewables": (
        "gold.mart_renewable_share",
        "region date_utc:d renewable_mwh:n nonrenewable_mwh:n unclassified_mwh:n "
        "classified_mwh:n net_generation_mwh:n renewable_share_pct:n",
    ),
    "weather": (
        "gold.mart_weather_demand",
        "region observed_at:t date_utc:d local_month:i demand_mwh:n temperature_c:n "
        "humidity_pct:n precipitation_mm:n wind_kmh:n solar_wm2:n",
    ),
    "forecasts": (
        "gold.mart_forecast_hourly",
        "region model issue_at:t target_at:t date_utc:d segment prediction_mwh:n actual_mwh:n "
        "absolute_error_mwh:n is_current_future:b",
    ),
    "performance": (
        "gold.mart_forecast_performance",
        "region model issue_at:t date_utc:d segment samples:i mae:n rmse:n wape_pct:n mape_pct:n",
    ),
    "fuel": ("warehouse.dim_fuel_type", "fuel fuel_name renewable:b"),
}
CALCULATED = {
    "calendar": [
        ("Month", "FORMAT('calendar'[date_utc], \"yyyy-MM\")", "string"),
        ("Year", "YEAR('calendar'[date_utc])", "int64"),
    ],
    "demand": [
        ("Day type", 'IF(\'demand\'[local_weekday]>=6,"Weekend","Weekday")', "string"),
        (
            "Season",
            "SWITCH(TRUE(),'demand'[local_month] IN {12,1,2},\"Winter\","
            '\'demand\'[local_month]<=5,"Spring",\'demand\'[local_month]<=8,"Summer","Autumn")',
            "string",
        ),
    ],
    "weather": [
        ("Temperature band °C", "5*INT('weather'[temperature_c]/5)", "int64"),
        ("Humidity band %", "MIN(90,10*INT('weather'[humidity_pct]/10))", "int64"),
    ],
    "fuel": [
        (
            "Fuel class",
            "IF(ISBLANK('fuel'[renewable]),\"Unclassified\","
            'IF(\'fuel\'[renewable],"Renewable","Nonrenewable"))',
            "string",
        )
    ],
}
TYPES = {
    "s": ("string", "type text"),
    "n": ("double", "type number"),
    "i": ("int64", "Int64.Type"),
    "t": ("dateTime", "type datetime"),
    "d": ("dateTime", "type date"),
    "b": ("boolean", "type logical"),
}
PARAMETERS = {
    "GridSource": "CSV",
    "GridExportFolder": r"C:\GridPulse\data\exports",
    "GridServer": "localhost:5432",
    "GridDatabase": "gridpulse",
}


def semantic_model() -> dict:
    import json

    model = {
        "culture": "en-US",
        "defaultPowerBIDataSourceVersion": "powerBI_V3",
        "tables": [],
        "relationships": [],
        "expressions": [],
    }
    for name, value in PARAMETERS.items():
        model["expressions"].append(
            {
                "name": name,
                "kind": "m",
                "expression": f'"{value}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
            }
        )
    for table, (relation, fields) in TABLES.items():
        columns, transforms = [], []
        for field in fields.split():
            name, _, kind = field.partition(":")
            kind = kind or "s"
            tabular, power_query = TYPES[kind]
            column = {
                "name": name,
                "dataType": tabular,
                "sourceColumn": name,
                "summarizeBy": "none",
            }
            if kind in {"d", "t"}:
                column["formatString"] = "yyyy-MM-dd" if kind == "d" else "yyyy-MM-dd HH:mm"
            columns.append(column)
            if kind == "t":
                transforms.append(
                    f'{{"{name}", each DateTimeZone.RemoveZone(DateTimeZone.SwitchZone('
                    'DateTimeZone.From(_, "en-US"), 0)), type datetime}'
                )
            else:
                transforms.append(f'{{"{name}", each if _ = "" then null else _, type any}}')
        mappings = ", ".join(
            f'{{"{column["name"]}", {TYPES[field.partition(":")[2] or "s"][1]}}}'
            for field, column in zip(fields.split(), columns, strict=True)
        )
        for name, expression, data_type in CALCULATED.get(table, []):
            columns.append(
                {
                    "type": "calculated",
                    "name": name,
                    "dataType": data_type,
                    "expression": expression,
                    "summarizeBy": "none",
                }
            )
        query = f"select * from {relation}"
        lines = [
            "let",
            '    Input = if GridSource = "CSV" then',
            '        Table.PromoteHeaders(Csv.Document(File.Contents(GridExportFolder & "\\'
            + table
            + '.csv"), [Delimiter=",", Encoding=65001]), [PromoteAllScalars=true])',
            '    else if GridSource = "PostgreSQL" then',
            f"        PostgreSQL.Database(GridServer, GridDatabase, [Query={json.dumps(query)}])",
            '    else error "Choose CSV or PostgreSQL in the GridSource parameter",',
            "    Normalized = Table.TransformColumns(Input, {" + ", ".join(transforms) + "}),",
            "    Typed = Table.TransformColumnTypes(Normalized, {" + mappings + '}, "en-US")',
            "in",
            "    Typed",
        ]
        model["tables"].append(
            {
                "name": table,
                "columns": columns,
                "measures": [
                    {"name": name, "expression": formula, "formatString": fmt}
                    for name, (owner, formula, fmt) in MEASURES.items()
                    if owner == table
                ],
                "partitions": [
                    {"name": table, "mode": "import", "source": {"type": "m", "expression": lines}}
                ],
            }
        )
        if table not in {"region", "calendar", "fuel"}:
            for dimension, column in (("region", "region"), ("calendar", "date_utc")):
                model["relationships"].append(
                    {
                        "name": f"{table}_{dimension}",
                        "fromTable": table,
                        "fromColumn": column,
                        "toTable": dimension,
                        "toColumn": column,
                    }
                )
        if table == "generation":
            model["relationships"].append(
                {
                    "name": "generation_fuel",
                    "fromTable": table,
                    "fromColumn": "fuel",
                    "toTable": "fuel",
                    "toColumn": "fuel",
                }
            )
    return {"compatibilityLevel": 1600, "model": model}
