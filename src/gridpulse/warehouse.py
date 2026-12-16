"""Load Silver rows into PostgreSQL with transaction-scoped upserts."""

import logging
import os
from datetime import UTC, datetime
from itertools import islice

import psycopg
from psycopg import sql

from gridpulse.config import require_env
from gridpulse.spark_job import spark_session
from gridpulse.state import state

FUEL_CLASS = {
    "SUN": True,
    "WND": True,
    "WAT": True,
    "GEO": True,
    "BIO": True,
    "NUC": False,
    "COL": False,
    "NG": False,
    "OIL": False,
    "OTH": None,
    "UNK": None,
}
LOG = logging.getLogger(__name__)
LOADS = {
    "demand": ("fact_demand", ("region", "observed_at", "kind"), ("value_mwh",)),
    "published_forecast": ("fact_demand", ("region", "observed_at", "kind"), ("value_mwh",)),
    "net_generation": ("fact_net_generation", ("region", "observed_at"), ("value_mwh",)),
    "fuel_generation": ("fact_generation", ("region", "observed_at", "fuel"), ("value_mwh",)),
    "weather": (
        "fact_weather",
        ("region", "observed_at"),
        (
            "temperature_c",
            "humidity_pct",
            "precipitation_mm",
            "wind_kmh",
            "solar_wm2",
            "latitude",
            "longitude",
        ),
    ),
}


def connect():
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "gridpulse"),
        user=os.getenv("POSTGRES_USER", "gridpulse"),
        password=require_env("POSTGRES_PASSWORD"),
        options="-c timezone=UTC -c search_path=warehouse,public",
        connect_timeout=8,
    )


def migrate(db, settings) -> None:
    for path in sorted((settings.root / "warehouse/migrations").glob("*.sql")):
        db.execute(path.read_text(encoding="utf-8"), prepare=False)
    with db.cursor() as cursor:
        cursor.executemany(
            """insert into dim_region values (%s,%s,%s,%s,%s,%s)
               on conflict (region) do update set name=excluded.name, city=excluded.city,
               timezone=excluded.timezone, latitude=excluded.latitude, longitude=excluded.longitude""",
            [
                (code, row["name"], row["city"], row["timezone"], row["latitude"], row["longitude"])
                for code, row in settings.regions.items()
            ],
        )


def sync_audit(db, settings) -> None:
    with state(settings.data / "state/ingestion.sqlite") as audit, db.cursor() as cursor:
        cursor.executemany(
            """insert into ingestion_batch
               (batch_id,source,dataset,region,backend,start_date,end_date,extracted_at,
                received,accepted,rejected,bronze_key,status,error)
               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
               on conflict (batch_id) do update
               set status=excluded.status, received=excluded.received, accepted=excluded.accepted,
                   rejected=excluded.rejected, bronze_key=excluded.bronze_key, error=excluded.error""",
            [tuple(row) for row in audit.execute("select * from batch")],
        )
        cursor.executemany(
            """insert into ingestion_watermark values (%s,%s,%s,%s)
               on conflict (backend,dataset,region) do update
               set end_date=greatest(ingestion_watermark.end_date,excluded.end_date)""",
            [tuple(row) for row in audit.execute("select * from watermark")],
        )


def upsert(db, dataset: str, records: list[dict]) -> None:
    table, keys, measures = LOADS[dataset]
    updates = (*measures, "batch_id", "extracted_at")
    columns = (*keys, *updates)
    identifiers = sql.SQL(", ").join(map(sql.Identifier, columns))
    key_sql = sql.SQL(", ").join(map(sql.Identifier, keys))
    assignments = sql.SQL(", ").join(
        sql.SQL("{0}=excluded.{0}").format(sql.Identifier(column)) for column in updates
    )
    query = sql.SQL(
        """insert into {table} ({cols}) values ({placeholders})
           on conflict ({keys}) do update set {assignments}
           where (excluded.extracted_at, excluded.batch_id) >= ({table}.extracted_at, {table}.batch_id)"""
    ).format(
        table=sql.Identifier(table),
        cols=identifiers,
        placeholders=sql.SQL(", ").join([sql.Placeholder()] * len(columns)),
        keys=key_sql,
        assignments=assignments,
    )
    with db.cursor() as cursor:
        cursor.executemany(
            "insert into dim_datetime(observed_at) values (%s) on conflict do nothing",
            [(stamp,) for stamp in {record["observed_at"] for record in records}],
        )
        if dataset == "fuel_generation":
            fuels = {record["fuel"]: record["fuel_name"] for record in records}
            cursor.executemany(
                """insert into dim_fuel_type values (%s,%s,%s)
                   on conflict (fuel) do nothing""",
                [(fuel, name, FUEL_CLASS.get(fuel)) for fuel, name in fuels.items()],
            )
        cursor.executemany(query, [tuple(record[key] for key in columns) for record in records])


def load(settings) -> dict:
    from pyspark.sql import functions as f

    target = settings.data / "silver" / settings.backend
    if not target.exists():
        raise ValueError("Run the Spark processing step before loading the warehouse")
    counts = {}
    spark = spark_session()
    try:
        records = spark.read.parquet(str(target)).withColumns(
            {
                # Spark's Python datetime conversion can use the machine's local timezone.
                "observed_at": f.date_format("observed_at", "yyyy-MM-dd'T'HH:mm:ss'Z'"),
                "extracted_at": f.date_format("extracted_at", "yyyy-MM-dd'T'HH:mm:ss.SSSSSS'Z'"),
            }
        )
        with connect() as db:
            db.execute("select pg_advisory_xact_lock(730930)")
            migrate(db, settings)
            sync_audit(db, settings)
            for dataset, (_, keys, measures) in LOADS.items():
                stored_keys = tuple(key for key in keys if key != "kind")
                columns = (*stored_keys, *measures, "batch_id", "extracted_at")
                if dataset == "fuel_generation":
                    columns += ("fuel_name",)
                # Spark materializes a full partition for toLocalIterator. Project the warehouse
                # fields first and spread the region-hours to keep a full-year fuel partition small.
                iterator = (
                    records.filter(f.col("dataset") == dataset)
                    .select(*columns)
                    .repartition(16, f.xxhash64("region", "observed_at"))
                    .toLocalIterator()
                )
                counts[dataset] = 0
                while batch := list(islice(iterator, 2000)):
                    rows = [row.asDict() for row in batch]
                    for row in rows:
                        row["kind"] = dataset
                        for field in ("observed_at", "extracted_at"):
                            row[field] = datetime.fromisoformat(row[field]).astimezone(UTC)
                    upsert(db, dataset, rows)
                    counts[dataset] += len(rows)
                LOG.info("event=warehouse_staged dataset=%s rows=%d", dataset, counts[dataset])
    finally:
        spark.stop()
    return counts
