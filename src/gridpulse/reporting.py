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

from psycopg import sql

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
POWERBI_COLUMNS = {
    "calendar": """
        , to_char(date_utc, 'YYYY-MM') as "Month", extract(year from date_utc)::bigint as "Year"
    """,
    "demand": """
        , case when local_weekday >= 6 then 'Weekend' else 'Weekday' end as "Day type"
        , case when local_month in (12, 1, 2) then 'Winter'
               when local_month <= 5 then 'Spring' when local_month <= 8 then 'Summer'
               else 'Autumn' end as "Season"
    """,
    "weather": """
        , (5 * floor(temperature_c / 5))::bigint as "Temperature band °C"
        , case when humidity_pct is not null
               then least(90, 10 * floor(humidity_pct / 10))::bigint end as "Humidity band %"
    """,
    "fuel": """
        , case when renewable then 'Renewable' when not renewable then 'Nonrenewable'
               else 'Unclassified' end as "Fuel class"
    """,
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


def publish_powerbi() -> dict:
    """Atomically replace the local DirectQuery snapshot after pipeline verification."""
    with connect() as db:
        # Serialize publishers before taking a consistent snapshot of the source relations.
        db.autocommit = True
        db.execute("select pg_advisory_lock(17481, 7852)")
        with db.transaction():
            db.execute("set transaction isolation level repeatable read")
            db.execute("create schema if not exists powerbi")
            db.execute("create schema if not exists powerbi_snapshot")
            db.execute("create schema if not exists powerbi_live")
            for table, source in TABLES.items():
                relation = sql.Identifier("powerbi_snapshot", table)
                query = sql.SQL("select *{} from {}").format(
                    sql.SQL(POWERBI_COLUMNS.get(table, "")), sql.Identifier(*source.split("."))
                )
                db.execute(
                    sql.SQL("create table if not exists {} as {} with no data").format(
                        relation, query
                    )
                )
                # Ordinary tables have no dependency on the dbt relations they were copied from.
                # DELETE preserves visibility of the previous rows for concurrent readers.
                db.execute(sql.SQL("delete from {}").format(relation))
                db.execute(sql.SQL("insert into {} {}").format(relation, query))
                db.execute(
                    sql.SQL("create or replace view {} as select * from {}").format(
                        sql.Identifier("powerbi_live", table), relation
                    )
                )
            db.execute(
                "create table if not exists powerbi.publication "
                "(id boolean primary key check (id), refreshed_at timestamptz not null)"
            )
            refreshed_at = db.execute(
                "insert into powerbi.publication values (true, clock_timestamp()) "
                "on conflict (id) do update set refreshed_at = excluded.refreshed_at "
                "returning refreshed_at"
            ).fetchone()[0]
            if db.execute("select 1 from pg_roles where rolname = 'gridpulse_powerbi'").fetchone():
                db.execute("grant usage on schema powerbi_live to gridpulse_powerbi")
                db.execute("grant select on all tables in schema powerbi_live to gridpulse_powerbi")
    return {"tables": len(TABLES), "refreshed_at": refreshed_at}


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
