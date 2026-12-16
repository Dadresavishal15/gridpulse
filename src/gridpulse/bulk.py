"""Import the EIA's public six-month balance files with source lineage."""

import csv
import logging
from collections import defaultdict
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path

from gridpulse.api import SourceError
from gridpulse.ingest import persist_batch
from gridpulse.sources import EIA_TYPES
from gridpulse.state import state
from gridpulse.storage import make_store

LOG = logging.getLogger(__name__)
HOUR = "UTC Time at End of Hour"
REGION = "Balancing Authority"
METRICS = {
    "demand": "Demand (MW)",
    "published_forecast": "Demand Forecast (MW)",
    "net_generation": "Net Generation (MW)",
}
FUEL_NAMES = {
    "Coal": ("COL", "Coal"),
    "Natural Gas": ("NG", "Natural gas"),
    "Nuclear": ("NUC", "Nuclear"),
    "All Petroleum Products": ("OIL", "Petroleum"),
    "Hydropower and Pumped Storage": ("WAT", "Hydro"),
    "Hydropower Excluding Pumped Storage": ("WAT", "Hydro"),
    "Pumped Storage": ("PS", "Pumped storage"),
    "Solar": ("SUN", "Solar"),
    "Solar without Integrated Battery Storage": ("SUN", "Solar"),
    "Solar with Integrated Battery Storage": ("SUN", "Solar"),
    "Wind": ("WND", "Wind"),
    "Wind without Integrated Battery Storage": ("WND", "Wind"),
    "Wind with Integrated Battery Storage": ("WND", "Wind"),
    "Battery Storage": ("BAT", "Battery storage"),
    "Other Energy Storage": ("OES", "Other energy storage"),
    "Unknown Energy Storage": ("UES", "Unknown energy storage"),
    "Geothermal": ("GEO", "Geothermal"),
    "Other Fuel Sources": ("OTH", "Other fuel"),
    "Unknown Fuel Sources": ("UNK", "Unknown fuel"),
}
FUEL_PREFIX = "Net Generation (MW) from "


def balance_rows(path: Path, raw_key: str, regions: set[str], start: date, end: date, days: int):
    """Convert observed MW averages to one-hour MWh and keep the original CSV location."""
    buckets = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = set(reader.fieldnames or [])
        missing = {HOUR, REGION, *METRICS.values()} - headers
        if missing:
            raise ValueError(f"Missing balance file columns in {path.name}: {sorted(missing)}")
        fuels = {
            column: identity
            for name, identity in FUEL_NAMES.items()
            if (column := FUEL_PREFIX + name) in headers
        }
        if not fuels:
            raise ValueError(f"Missing recognized fuel columns in {path.name}")
        for row in reader:
            region = row[REGION]
            if region not in regions:
                continue
            try:
                stamp = datetime.strptime(row[HOUR], "%m/%d/%Y %I:%M:%S %p")
            except (TypeError, ValueError):
                raise ValueError(
                    f"Invalid UTC hour in {path.name} at line {reader.line_num}"
                ) from None
            observed = stamp.date()
            if not start <= observed < end:
                continue
            first = start + timedelta(days=((observed - start).days // days) * days)
            base = {
                "period": stamp.isoformat(),
                "respondent": region,
                "value-units": "megawatthours",
            }
            provenance = {"raw_key": raw_key, "csv_line": reader.line_num, HOUR: row[HOUR]}
            for dataset, column in METRICS.items():
                buckets[first, region, dataset].append(
                    {
                        **base,
                        "type": EIA_TYPES[dataset],
                        "value": row[column],
                        "_original": {**provenance, "fields": {column: row[column]}},
                    }
                )

            reported = defaultdict(dict)
            for column, identity in fuels.items():
                if row[column] not in ("", None):
                    reported[identity][column] = row[column]
            for (code, fuel), values in reported.items():
                try:
                    generation = sum(float(value) for value in values.values())
                except ValueError:
                    generation = None
                buckets[first, region, "fuel_generation"].append(
                    {
                        **base,
                        "fueltype": code,
                        "type-name": fuel,
                        "value": generation,
                        "_original": {**provenance, "fields": values},
                    }
                )
    return buckets


def import_balances(settings, paths: list[Path], start: date, end: date) -> dict:
    if end <= start:
        raise ValueError("The EIA balance import requires a non-empty date range")
    settings.organize()
    store = make_store(settings)
    periods = []
    missing_batches = []
    days = settings.pipeline["chunk_days"]
    with state(settings.data / "state/ingestion.sqlite") as db:
        for path in sorted(paths):
            body = path.read_bytes()
            checksum = sha256(body).hexdigest()
            raw_key = f"raw/source=eia-bulk/dataset=balance/{path.stem}/{checksum[:16]}.csv"
            store.put(raw_key, body)
            del body
            buckets = balance_rows(path, raw_key, set(settings.regions), start, end, days)
            for (first, region, dataset), records in sorted(buckets.items()):
                last = min(first + timedelta(days=days), end)
                identity = f"{settings.backend}|{checksum}|{first}|{last}|{region}|{dataset}"
                batch_id = "bulk-" + sha256(identity.encode()).hexdigest()[:27]
                try:
                    persist_batch(
                        settings,
                        store,
                        db,
                        "eia-bulk",
                        dataset,
                        region,
                        first,
                        last,
                        lambda _partition: records,
                        batch_id,
                    )
                except SourceError:
                    missing_batches.append(
                        {"region": region, "dataset": dataset, "start": str(first)}
                    )
            periods.append({"filename": path.name, "sha256": checksum, "batches": len(buckets)})
            LOG.info("event=eia_balance_import filename=%s batches=%d", path.name, len(buckets))
    if not any(period["batches"] for period in periods):
        raise ValueError(
            "The balance files contained no rows in the selected date range and regions"
        )
    return {"files": periods, "empty_valid_batches": missing_batches}
