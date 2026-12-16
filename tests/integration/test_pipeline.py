"""Exercise the full stack using explicitly synthetic EIA and weather responses."""

import csv
import json
import math
import os
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
import requests

from gridpulse.coverage import coverage
from gridpulse.forecast import train
from gridpulse.ingest import ingest
from gridpulse.reporting import analytics, dbt, exports, publish_powerbi
from gridpulse.sources import DATASETS, WEATHER_FIELDS
from gridpulse.spark_job import process
from gridpulse.warehouse import connect, load

ROOT = Path(__file__).resolve().parents[2]
START = date(2024, 1, 1)
END = date(2024, 2, 12)
HOURS = (END - START).days * 24


def fixture_response(_session, url, *, params, timeout):
    beginning = datetime.fromisoformat(params.get("start", params.get("start_date", "")))
    end = datetime.fromisoformat(params.get("end", params.get("end_date", "")))
    end += timedelta(days=1) if "start_date" in params else timedelta(hours=1)
    times = [beginning + timedelta(hours=i) for i in range((end - beginning).days * 24)]
    temp = [20 + 15 * math.sin(stamp.hour / 24 * 2 * math.pi) for stamp in times]
    if url.endswith("archive"):
        body = {
            "latitude": 38.5,
            "longitude": -121.5,
            "utc_offset_seconds": 0,
            "hourly": {
                "time": [stamp.isoformat(timespec="minutes") for stamp in times],
                "temperature_2m": temp,
                "relative_humidity_2m": [65] * len(times),
                "precipitation": [0] * len(times),
                "wind_speed_10m": [15] * len(times),
                "shortwave_radiation": [100] * len(times),
            },
            "hourly_units": {name: unit for name, (_, unit) in WEATHER_FIELDS.items()},
        }
    else:
        rows = []
        for timestamp, temperature in zip(times, temp, strict=True):
            load = 15500 + 85 * temperature + 1400 * (timestamp.weekday() < 5)
            row = {
                "period": timestamp.strftime("%Y-%m-%dT%H"),
                "respondent": "CISO",
                "value-units": "megawatthours",
            }
            if "fuel-type-data" in url:
                for fuel, name, amount in [
                    ("SUN", "Solar", 2400),
                    ("WND", "Wind", 4000),
                    ("NG", "Natural gas", 7000),
                    ("OTH", "Other", 50),
                ]:
                    rows.append({**row, "fueltype": fuel, "type-name": name, "value": amount})
            else:
                kind = params["facets[type][]"]
                rows.append(
                    {
                        **row,
                        "type": kind,
                        "value": {"D": load, "DF": load + 450, "NG": load - 50}[kind],
                    }
                )
        offset, length = params["offset"], params["length"]
        body = {"response": {"total": len(rows), "data": rows[offset : offset + length]}}
    response = requests.Response()
    response.status_code = 200
    response._content = json.dumps(body).encode()
    return response


@pytest.mark.integration
def test_fixture_pipeline(settings, monkeypatch):
    if os.getenv("GRIDPULSE_INTEGRATION") != "1":
        pytest.skip("Set GRIDPULSE_INTEGRATION=1 with dedicated PostgreSQL and Java 17")
    assert os.getenv("POSTGRES_DB", "").startswith("gridpulse_test"), (
        "Integration requires a dedicated database with the gridpulse_test prefix"
    )
    for folder in ("warehouse", "dbt_gridpulse", "analytics"):
        shutil.copytree(
            ROOT / folder,
            settings.root / folder,
            ignore=shutil.ignore_patterns("target", "logs", ".user.yml"),
        )
    monkeypatch.setenv("EIA_API_KEY", "fixture-value")
    monkeypatch.setattr(requests.Session, "get", fixture_response)
    settings.pipeline["page_size"] = 128
    settings.pipeline["forecast_backtests"] = 2

    for mode in (False, False, True):
        ingest(settings, list(DATASETS), ["CISO"], START, END, incremental=mode)
    counts = process(settings)
    assert counts == {"bronze_rows": HOURS * 16, "silver_rows": HOURS * 8, "duplicates": HOURS * 8}
    first = load(settings)
    assert load(settings) == first
    with connect() as db:
        assert db.execute("select count(*) from fact_demand").fetchone()[0] == HOURS * 2
        assert db.execute("select count(*) from fact_generation").fetchone()[0] == HOURS * 4
    for command in ("compile", "build"):
        dbt(settings, command)
    result = train(settings)
    assert result["CISO"]["status"] == "trained"
    scores = result["CISO"]["windows"]
    assert {score["model"] for score in scores if score["segment"] == "test"} == {
        "seasonal_naive",
        "gradient_boosting",
        "holt_winters",
        "eia_published",
    }
    with connect() as db:
        assert db.execute("select count(*) from fact_eia_benchmark").fetchone()[0] == 2
    for command in ("build", "test", "docs generate"):
        dbt(settings, command)
    assert (settings.root / "dbt_gridpulse/target/catalog.json").is_file()
    output = exports(settings)
    assert len(output) == 10 and output["demand"]["rows"] == HOURS
    with (settings.data / "exports/demand.csv").open(newline="", encoding="utf-8") as stream:
        assert len(list(csv.DictReader(stream))) == HOURS
    info = coverage(settings, START, END)
    assert [row["observed"] for row in info["datasets"]["weather"] if row["region"] == "CISO"] == [
        HOURS
    ]
    queries = analytics(settings, {"start": START, "end": END, "region": "CISO", "hot_c": 30})
    assert len(queries) == 26
    assert queries["23_forecast_actual"]["rows"] == 168 * 3
    first_publication = publish_powerbi()
    assert first_publication["tables"] == 10
    dbt(settings, "build")
    with connect() as db:
        assert db.execute("select count(*) from powerbi_live.demand").fetchone()[0] == HOURS
        assert (
            db.execute("select refreshed_at from powerbi.publication").fetchone()[0]
            == (first_publication["refreshed_at"])
        )
    assert publish_powerbi()["refreshed_at"] >= first_publication["refreshed_at"]
    with connect() as db:
        assert db.execute("select count(*) from powerbi_live.demand").fetchone()[0] == HOURS
        assert (
            db.execute('select count(distinct "Month") from powerbi_live.calendar').fetchone()[0]
            > 1
        )
