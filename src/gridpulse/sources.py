"""Implement paged EIA and date-chunked Open-Meteo source contracts."""

from datetime import date, timedelta

from gridpulse.api import SourceError

WEATHER_FIELDS = {
    "temperature_2m": ("temperature_c", "°C"),
    "relative_humidity_2m": ("humidity_pct", "%"),
    "precipitation": ("precipitation_mm", "mm"),
    "wind_speed_10m": ("wind_kmh", "km/h"),
    "shortwave_radiation": ("solar_wm2", "W/m²"),
}
EIA_TYPES = {"demand": "D", "published_forecast": "DF", "net_generation": "NG"}
DATASETS = (*EIA_TYPES, "fuel_generation", "weather")


def eia_pages(
    get, base: str, key: str, dataset: str, region: str, start: date, end: date, size: int
):
    fuel = dataset == "fuel_generation"
    facet = "fueltype" if fuel else "type"
    route = "fuel-type-data" if fuel else "region-data"
    params = {
        "api_key": key,
        "frequency": "hourly",
        "data[0]": "value",
        "start": f"{start}T00",
        "end": f"{end - timedelta(days=1)}T23",
        "facets[respondent][]": region,
        "sort[0][column]": "period",
        "sort[0][direction]": "asc",
        "sort[1][column]": facet,
        "sort[1][direction]": "asc",
        "length": size,
    }
    if not fuel:
        params["facets[type][]"] = EIA_TYPES[dataset]
    offset = 0
    expected_total = None
    while True:
        payload = get(f"{base.rstrip('/')}/{route}/data/", {**params, "offset": offset})
        try:
            response = payload["response"]
            total = int(response["total"])
            rows = response["data"]
        except (KeyError, TypeError, ValueError):
            raise SourceError("Malformed EIA response envelope") from None
        if expected_total is None:
            expected_total = total
        if (
            total != expected_total
            or not isinstance(rows, list)
            or total < 0
            or len(rows) > size
            or offset + len(rows) > total
        ):
            raise SourceError("Inconsistent EIA pagination")
        yield from rows
        offset += len(rows)
        if offset == total:
            return
        if not rows:
            raise SourceError("EIA pagination stopped before the reported total")


def weather_rows(get, url: str, region: dict, start: date, end: date, model: str):
    payload = get(
        url,
        {
            "latitude": region["latitude"],
            "longitude": region["longitude"],
            "start_date": start.isoformat(),
            "end_date": (end - timedelta(days=1)).isoformat(),
            "hourly": ",".join(WEATHER_FIELDS),
            "timezone": "GMT",
            "models": model,
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "precipitation_unit": "mm",
        },
    )
    try:
        if payload["utc_offset_seconds"] != 0:
            raise SourceError("Expected Open-Meteo timestamps in UTC")
        units, hourly = payload["hourly_units"], payload["hourly"]
        times = hourly["time"]
        if not isinstance(times, list):
            raise SourceError("Expected an Open-Meteo hour array")
        fields = {name: hourly[name] for name in WEATHER_FIELDS if name in hourly}
        required = set(WEATHER_FIELDS) - {"shortwave_radiation"}
        if not required <= fields.keys():
            raise SourceError("Open-Meteo response omitted a required field")
        for name, values in fields.items():
            if (
                units.get(name) != WEATHER_FIELDS[name][1]
                or not isinstance(values, list)
                or len(values) != len(times)
            ):
                raise SourceError(f"Invalid Open-Meteo array or unit for {name}")
        lat, lon = payload["latitude"], payload["longitude"]
    except (KeyError, TypeError, AttributeError):
        raise SourceError("Malformed Open-Meteo response envelope") from None
    for index, hour in enumerate(times):
        yield {
            "time": hour,
            "latitude": lat,
            "longitude": lon,
            **{name: values[index] for name, values in fields.items()},
        }
