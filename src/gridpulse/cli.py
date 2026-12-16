"""Run individual GridPulse stages or the full local workflow."""

import argparse
import logging
import os
import sys
from datetime import UTC, date, datetime, timedelta

from gridpulse.config import load_settings
from gridpulse.sources import DATASETS

DBT_COMMANDS = ("debug", "compile", "build", "test", "docs generate")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    for step in ("process", "load", "forecast", "export", "verify", "publish-powerbi"):
        commands.add_parser(step)
    for step in ("ingest", "run", "coverage", "analytics", "import-eia"):
        command = commands.add_parser(step)
        command.add_argument("--start", type=date.fromisoformat)
        command.add_argument("--end", type=date.fromisoformat, help="End date is exclusive")
        if step in {"ingest", "run"}:
            command.add_argument("--dataset", action="append", choices=DATASETS)
            command.add_argument("--region", action="append")
            command.add_argument("--mode", choices=("backfill", "incremental"), default="backfill")
        if step == "analytics":
            command.add_argument("--region")
            command.add_argument("--hot-c", type=float, default=30)
        if step == "coverage":
            command.add_argument("--mode", choices=("backfill", "incremental"), default="backfill")
            command.add_argument("--layer", choices=("bronze", "warehouse"), default="warehouse")
        if step == "import-eia":
            from pathlib import Path

            command.add_argument(
                "files", type=Path, nargs="+", help="Official EIA balance CSV files"
            )
    dbt = commands.add_parser("dbt")
    dbt.add_argument("operation", choices=DBT_COMMANDS)
    return root


def execute(args, settings) -> None:
    from gridpulse.bulk import import_balances
    from gridpulse.coverage import coverage
    from gridpulse.forecast import train
    from gridpulse.ingest import ingest
    from gridpulse.reporting import (
        analytics,
        dbt,
        exports,
        publish_powerbi,
        track,
        verify,
        write_json,
    )
    from gridpulse.spark_job import process
    from gridpulse.warehouse import load

    def persist(command, operation):
        result = track(settings, command, operation)
        if result is not None and command != "verify":
            write_json(
                settings.data / "state/results" / settings.backend, f"{command}.json", result
            )

    if args.command in {"ingest", "run"}:
        regions = args.region or list(settings.regions)
        invalid = set(regions).difference(settings.regions)
        if invalid:
            raise ValueError("Unknown region codes: " + ", ".join(sorted(invalid)))
        datasets = args.dataset or list(DATASETS)
        persist(
            "ingest",
            lambda: ingest(
                settings,
                datasets,
                regions,
                args.start,
                args.end,
                incremental=args.mode == "incremental",
            ),
        )
        if args.command == "ingest":
            return

    def date_bounds():
        end = date.fromisoformat(settings.pipeline["end"])
        if getattr(args, "mode", "") == "incremental":
            end = datetime.now(UTC).date() - timedelta(
                days=settings.pipeline["publication_delay_days"]
            )
        return args.start or date.fromisoformat(settings.pipeline["start"]), args.end or end

    operations = {
        "process": lambda: process(settings),
        "load": lambda: load(settings),
        "dbt": lambda: dbt(settings, "build" if args.command == "run" else args.operation),
        "forecast": lambda: train(settings),
        "export": lambda: exports(settings),
        "publish-powerbi": publish_powerbi,
        "analytics": lambda: analytics(
            settings,
            {
                "start": date_bounds()[0],
                "end": date_bounds()[1],
                "region": getattr(args, "region", None),
                "hot_c": getattr(args, "hot_c", 30),
            },
        ),
        "verify": lambda: verify(settings),
        "coverage": lambda: coverage(
            settings, *date_bounds(), layer=getattr(args, "layer", "warehouse")
        ),
        "import-eia": lambda: import_balances(settings, args.files, *date_bounds()),
    }
    if args.command == "run":
        for step in ("process", "load", "dbt", "forecast", "dbt", "export", "coverage", "verify"):
            persist(step, operations[step])
    else:
        persist(args.command, operations[args.command])


def main() -> None:
    logging.basicConfig(
        level=os.getenv("GRIDPULSE_LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    args = parser().parse_args()
    try:
        settings = load_settings()
        logging.info(
            "event=step_started command=%s storage_backend=%s", args.command, settings.backend
        )
        execute(args, settings)
    except Exception as exc:
        logging.error(
            "event=step_failed command=%s type=%s message=%s",
            args.command,
            type(exc).__name__,
            str(exc),
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
