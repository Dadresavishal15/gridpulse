"""One active workflow at a time for both scheduled ingestion and manual backfills."""

import os
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Param

CLI = "/opt/gridpulse-venv/bin/python -m gridpulse.cli"
DATE_RANGE_STEP = """set -e
args=("$GRIDPULSE_STEP" --mode "$GRIDPULSE_MODE")
if [[ -n "$GRIDPULSE_START" ]]; then args+=(--start "$GRIDPULSE_START"); fi
if [[ -n "$GRIDPULSE_END" ]]; then args+=(--end "$GRIDPULSE_END"); fi
exec /opt/gridpulse-venv/bin/python -m gridpulse.cli "${args[@]}"
"""
DATE_PARAMETERS = {
    "GRIDPULSE_MODE": "{{ params.mode }}",
    "GRIDPULSE_START": "{{ params.start }}",
    "GRIDPULSE_END": "{{ params.end }}",
}

with DAG(
    dag_id="gridpulse",
    description="Scheduled incremental ingestion and parameterized historical recovery",
    schedule=os.getenv("GRIDPULSE_SCHEDULE", "0 10 * * *") or None,
    start_date=pendulum.datetime(2025, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    params={
        "mode": Param("incremental", enum=["incremental", "backfill"]),
        "start": Param("", type="string", pattern=r"^(|\d{4}-\d{2}-\d{2})$"),
        "end": Param("", type="string", pattern=r"^(|\d{4}-\d{2}-\d{2})$"),
    },
    tags=["energy", "local"],
) as dag:
    previous = BashOperator(
        task_id="ingest_and_validate",
        bash_command=DATE_RANGE_STEP,
        env={**DATE_PARAMETERS, "GRIDPULSE_STEP": "ingest"},
        append_env=True,
        execution_timeout=timedelta(hours=4),
    )
    for task_id, command in [
        ("spark_silver", "process"),
        ("warehouse_upsert", "load"),
        ("dbt_quality_gate", "dbt build"),
        ("train_and_evaluate", "forecast"),
        ("refresh_forecast_marts", "dbt build"),
        ("export_powerbi", "export"),
    ]:
        current = BashOperator(
            task_id=task_id,
            bash_command=f"{CLI} {command}",
            execution_timeout=timedelta(hours=2),
        )
        previous >> current
        previous = current
    coverage = BashOperator(
        task_id="coverage",
        bash_command=DATE_RANGE_STEP,
        env={**DATE_PARAMETERS, "GRIDPULSE_STEP": "coverage"},
        append_env=True,
        execution_timeout=timedelta(minutes=15),
    )
    (
        previous
        >> coverage
        >> BashOperator(
            task_id="verification_report",
            bash_command=f"{CLI} verify",
            execution_timeout=timedelta(minutes=5),
        )
        >> BashOperator(
            task_id="publish_powerbi",
            bash_command=f"{CLI} publish-powerbi",
            execution_timeout=timedelta(minutes=15),
        )
    )
