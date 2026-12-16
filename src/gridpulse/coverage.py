"""Compute expected versus observed UTC hours, including absent regions."""

import json
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from gridpulse.config import Settings
from gridpulse.state import state
from gridpulse.storage import make_store
from gridpulse.warehouse import connect

OBSERVED = {
    "demand": ("fact_demand", "where kind = 'demand'"),
    "published_forecast": ("fact_demand", "where kind = 'published_forecast'"),
    "net_generation": ("fact_net_generation", ""),
    "fuel_generation": ("fact_generation", ""),
    "weather": ("fact_weather", ""),
}


def coverage(settings: Settings, start: date, end: date, layer: str = "warehouse") -> dict:
    if start >= end:
        raise ValueError("Coverage requires a non-empty end-exclusive interval")
    if layer == "bronze":
        reports = bronze_coverage(settings, start, end)
    elif layer == "warehouse":
        reports = warehouse_coverage(start, end)
    else:
        raise ValueError("Coverage layer must be bronze or warehouse")
    return {
        "layer": layer,
        "backend": settings.backend,
        "start": start.isoformat(),
        "end_exclusive": end.isoformat(),
        "datasets": reports,
    }


def summarize(region, expected, observed, missing) -> dict:
    return {
        "region": region,
        "expected": expected,
        "observed": observed,
        "coverage_pct": round(100 * observed / expected, 4),
        "missing_utc_ranges": gap_ranges(missing or []),
    }


def bronze_coverage(settings, start, end) -> dict:
    store = make_store(settings)
    with state(settings.data / "state/ingestion.sqlite") as db:
        batches = db.execute(
            """select dataset, region, bronze_key from batch where backend=? and status='persisted'
               and start_date < ? and end_date > ?""",
            (settings.backend, end.isoformat(), start.isoformat()),
        ).fetchall()
    observations = defaultdict(set)
    for batch in batches:
        seen = observations[batch["dataset"], batch["region"]]
        for line in store.get(batch["bronze_key"]).splitlines():
            stamp = datetime.fromisoformat(json.loads(line)["observed_at"])
            if start <= stamp.date() < end:
                seen.add(stamp)
    count = 24 * (end - start).days
    first = datetime.combine(start, datetime.min.time(), tzinfo=UTC)
    hours = [first + timedelta(hours=offset) for offset in range(count)]
    return {
        dataset: [
            summarize(region, count, len(seen), [hour for hour in hours if hour not in seen])
            for region in sorted(settings.regions)
            for seen in [observations[dataset, region]]
        ]
        for dataset in OBSERVED
    }


def warehouse_coverage(start, end) -> dict:
    reports = {}
    with connect() as db:
        for dataset, (table, condition) in OBSERVED.items():
            rows = db.execute(
                f"""with observed as (
                    select distinct region, observed_at from {table} {condition}
                ), expected as (
                    select r.region, ts from dim_region r
                    cross join generate_series(%s::date::timestamptz,
                         %s::date::timestamptz - interval '1 hour', interval '1 hour') ts
                )
                select e.region, count(*), count(o.observed_at),
                       array_agg(e.ts order by e.ts) filter (where o.observed_at is null)
                from expected e left join observed o
                    on e.region = o.region and e.ts = o.observed_at
                group by e.region order by e.region""",
                (start, end),
            ).fetchall()
            reports[dataset] = [
                summarize(region, expected, observed, missing)
                for region, expected, observed, missing in rows
            ]
    return reports


def gap_ranges(hours: list[datetime]) -> list[dict]:
    ranges = []
    if not hours:
        return ranges
    start = previous = hours[0]
    for hour in hours[1:]:
        if hour - previous != timedelta(hours=1):
            ranges.append(
                {
                    "start": start.isoformat(),
                    "end_exclusive": (previous + timedelta(hours=1)).isoformat(),
                }
            )
            start = hour
        previous = hour
    ranges.append(
        {"start": start.isoformat(), "end_exclusive": (previous + timedelta(hours=1)).isoformat()}
    )
    return ranges
