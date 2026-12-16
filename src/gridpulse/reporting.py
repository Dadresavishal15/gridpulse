"""Write analytical CSV exports and local run evidence."""

import csv
import json
import logging
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from gridpulse.state import state
from gridpulse.storage import LocalStore
from gridpulse.warehouse import connect

LOG = logging.getLogger(__name__)
TABLES = {
    "calendar": "warehouse.dim_calendar",
    "region": "warehouse.dim_region",
    "demand": "gold.mart_hourly_demand",
    "daily_demand": "gold.mart_daily_demand",
    "generation": "gold.int_hourly_generation",
    "renewables": "gold.mart_renewable_share",
    "weather": "gold.mart_weather_demand",
    "forecasts": "gold.mart_forecast_hourly",
    "performance": "gold.mart_forecast_performance",
    "fuel": "warehouse.dim_fuel_type",
}


def csv_export(db, path: Path, query: str, params=None) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with db.cursor() as cursor:
            cursor.execute(query, params)
            columns = [column.name for column in cursor.description]
            with NamedTemporaryFile(
                mode="w", dir=path.parent, encoding="utf-8", newline="", delete=False
            ) as stream:
                temp_path = Path(stream.name)
                writer = csv.writer(stream)
                writer.writerow(columns)
                writer.writerows(cursor)
            rows = cursor.rowcount
        temp_path.replace(path)
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)
    return {"rows": rows, "columns": columns}


def exports(settings) -> dict:
    queries = {name: f"select * from {relation}" for name, relation in TABLES.items()}
    with connect() as db:
        db.execute("set transaction isolation level repeatable read read only")
        return {
            name: csv_export(db, settings.data / "exports" / f"{name}.csv", query)
            for name, query in queries.items()
        }


def analytics(settings, params) -> dict:
    if params["start"] >= params["end"]:
        raise ValueError("Analytics require a non-empty date range")
    with connect() as db:
        db.execute("set transaction isolation level repeatable read read only")
        return {
            path.stem: csv_export(
                db,
                settings.data / "exports/analytics" / f"{path.stem}.csv",
                path.read_text(encoding="utf-8"),
                params,
            )
            for path in sorted((settings.root / "analytics").glob("*/*.sql"))
        }


def dbt(settings, command: str) -> None:
    project = str(settings.root / "dbt_gridpulse")
    worker = (
        "from dbt.cli.main import cli; cli()",
        *command.split(),
        "--project-dir",
        project,
        "--profiles-dir",
        project,
    )
    subprocess.run(
        [sys.executable, "-c", *worker],
        cwd=settings.root,
        check=True,
        env={**os.environ, "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"},
    )


def write_json(directory: Path, name: str, result) -> None:
    LocalStore(directory).put(name, (json.dumps(result, indent=2, default=str) + "\n").encode())


def track(settings, command: str, operation):
    started = datetime.now(UTC)
    status, error = "failed", None
    run_id = uuid4().hex
    try:
        result = operation()
        status = "passed"
        return result
    except Exception as exc:
        error = type(exc).__name__
        raise
    finally:
        finished = datetime.now(UTC)
        record = {
            "run_id": run_id,
            "step": command,
            "backend": settings.backend,
            "started_at": started,
            "finished_at": finished,
            "error": error,
            "duration_seconds": (finished - started).total_seconds(),
            "status": status,
        }
        write_json(settings.data / "state/runs", f"{run_id}.json", record)
        if command in {"load", "dbt", "forecast", "export", "analytics", "coverage"}:
            try:
                with connect() as db:
                    if db.execute("select to_regclass('warehouse.pipeline_execution')").fetchone()[
                        0
                    ]:
                        db.execute(
                            "insert into pipeline_execution values (%s,%s,%s,%s,%s,%s)",
                            (run_id, command, started, finished, status, error),
                        )
            except Exception as exc:
                LOG.warning("event=warehouse_audit_unavailable type=%s", type(exc).__name__)


def verify(settings) -> dict:
    with state(settings.data / "state/ingestion.sqlite") as db:
        batches = [
            dict(row)
            for row in db.execute(
                """select dataset,region,status,count(*) as batches,
                      sum(received) as received,sum(accepted) as accepted,sum(rejected) as rejected,
                      max(extracted_at) as last_extraction
               from batch where backend=? group by 1,2,3 order by 1,2,3""",
                (settings.backend,),
            )
        ]
        watermarks = [
            dict(row)
            for row in db.execute(
                "select * from watermark where backend=? order by dataset,region",
                (settings.backend,),
            )
        ]
    directory = settings.data / "state"
    runs = [
        json.loads(path.read_text(encoding="utf-8")) for path in (directory / "runs").glob("*.json")
    ]
    outputs = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in (directory / "results" / settings.backend).glob("*.json")
    }
    report = {
        "backend": settings.backend,
        "batches": batches,
        "watermarks": watermarks,
        "runs": sorted(runs, key=lambda row: row["started_at"]),
        "results": outputs,
    }
    write_json(directory, "verification.json", report)
    lines = [
        "# GridPulse pipeline verification",
        "",
        f"Storage backend is `{settings.backend}`.",
        "",
        "| Dataset | Region | Status | Batches | Received | Accepted | Rejected |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    keys = ("dataset", "region", "status", "batches", "received", "accepted", "rejected")
    for row in batches:
        lines.append("| " + " | ".join(str(row[key]) for key in keys) + " |")
    lines.extend(["", "## Recent executions", ""])
    lines.extend(
        f"- {row['step']} {row['status']} in {row['duration_seconds']:.2f}s on {row['started_at']}"
        for row in report["runs"][-15:]
    )
    if "coverage" in outputs:
        lines.extend(
            [
                "",
                "## Coverage",
                "",
                "| Dataset | Region | Observed | Expected | Coverage |",
                "| --- | --- | ---: | ---: | ---: |",
            ]
        )
        for dataset, regions in outputs["coverage"]["datasets"].items():
            for row in regions:
                lines.append(
                    f"| {dataset} | {row['region']} | {row['observed']} | "
                    f"{row['expected']} | {row['coverage_pct']}% |"
                )
    lines.extend(["", "See verification.json for UTC gaps and complete run records.", ""])
    LocalStore(directory).put("verification.md", "\n".join(lines).encode())
    return report
