"""Validate live source records while retaining their original values for audit."""

import math
import re
from datetime import UTC, date, datetime

from gridpulse.sources import EIA_TYPES, WEATHER_FIELDS


def utc_hour(value: str) -> datetime:
    if not isinstance(value, str) or "T" not in value:
        raise ValueError("Expected an ISO date and time")
    stamp = datetime.fromisoformat(value)
    stamp = stamp.replace(tzinfo=UTC) if stamp.tzinfo is None else stamp.astimezone(UTC)
    if stamp.minute or stamp.second or stamp.microsecond:
        raise ValueError("Timestamp is outside an hourly boundary")
    return stamp


def number(value) -> float:
    if isinstance(value, bool):
        raise ValueError("Boolean supplied for a numeric field")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError("Expected a numeric value") from None
    if not math.isfinite(result):
        raise ValueError("Expected a finite value")
    return result


def normalize(row, dataset: str, region: str, start: date, end: date) -> dict:
    if not isinstance(row, dict):
        raise ValueError("Expected an object row")
    stamp = utc_hour(row.get("time" if dataset == "weather" else "period"))
    if not start <= stamp.date() < end:
        raise ValueError("Observation outside requested interval")
    clean = {"observed_at": stamp.isoformat(), "dataset": dataset, "region": region}
    if dataset == "weather":
        latitude, longitude = number(row.get("latitude")), number(row.get("longitude"))
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ValueError("Weather coordinates are out of range")
        clean.update(latitude=latitude, longitude=longitude)
        for field, (column, _) in WEATHER_FIELDS.items():
            value = row.get(field)
            if value is None and field == "shortwave_radiation":
                clean[column] = None
            else:
                clean[column] = number(value)
        if not 0 <= clean["humidity_pct"] <= 100:
            raise ValueError("Humidity is out of range")
        if min(clean["precipitation_mm"], clean["wind_kmh"], clean["solar_wm2"] or 0) < 0:
            raise ValueError("Negative precipitation, wind speed, or radiation")
        return clean

    unit = str(row.get("value-units", "")).casefold()
    if row.get("respondent") != region or unit not in {"megawatthours", "mwh"}:
        raise ValueError("Unexpected EIA region or measurement unit")
    value = number(row.get("value"))
    if dataset == "fuel_generation":
        fuel = row.get("fueltype")
        if not isinstance(fuel, str) or not re.fullmatch(r"[A-Z0-9]{1,12}", fuel):
            raise ValueError("Invalid source fuel code")
        clean.update(fuel=fuel, fuel_name=str(row.get("type-name") or fuel))
    elif row.get("type") != EIA_TYPES[dataset]:
        raise ValueError("Unexpected EIA metric")
    if dataset in {"demand", "published_forecast"} and value < 0:
        raise ValueError("Negative demand")
    return {**clean, "value_mwh": value}
