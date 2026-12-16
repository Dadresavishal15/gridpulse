"""Read completed bronze batches, reconcile revisions and write typed Parquet."""

import logging
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from gridpulse.state import state
from gridpulse.storage import make_store

LOG = logging.getLogger(__name__)
COLUMNS = {
    "batch_id": "string",
    "extracted_at": "string",
    "original": "string",
    "observed_at": "string",
    "region": "string",
    "dataset": "string",
    "fuel": "string",
    "fuel_name": "string",
    "value_mwh": "double",
    "temperature_c": "double",
    "humidity_pct": "double",
    "precipitation_mm": "double",
    "wind_kmh": "double",
    "solar_wm2": "double",
    "latitude": "double",
    "longitude": "double",
}


def spark_session():
    from pyspark.sql import SparkSession

    return (
        SparkSession.builder.appName("GridPulse")
        .master("local[2]")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )


def transform(spark, source: Path, target: Path) -> dict:
    from pyspark.sql import Window
    from pyspark.sql import functions as f

    schema = ", ".join(f"{key} {kind}" for key, kind in COLUMNS.items())
    bronze = spark.read.schema(schema).option("mode", "FAILFAST").json(str(source))
    typed = bronze.withColumns(
        {
            "observed_at": f.to_timestamp("observed_at"),
            "extracted_at": f.to_timestamp("extracted_at"),
        }
    )
    invalid = typed.filter(
        f.col("observed_at").isNull()
        | f.col("extracted_at").isNull()
        | f.col("batch_id").isNull()
        | f.col("region").isNull()
        | f.col("dataset").isNull()
    )
    bad_count = invalid.count()
    if bad_count:
        invalid.write.mode("overwrite").parquet(str(target.parent / "invalid"))
        raise ValueError(f"Bronze contract violation: {bad_count} rows")
    grain = Window.partitionBy("dataset", "region", "observed_at", "fuel").orderBy(
        f.desc("extracted_at"),
        f.desc("batch_id"),
        f.desc("original"),
    )
    clean = typed.withColumn("rank", f.row_number().over(grain)).filter("rank = 1").drop("rank")
    clean = clean.withColumn("year", f.year("observed_at"))
    clean.write.mode("overwrite").partitionBy("dataset", "year").parquet(str(target))
    received = typed.count()
    silver_rows = spark.read.parquet(str(target)).count()
    return {
        "bronze_rows": received,
        "silver_rows": silver_rows,
        "duplicates": received - silver_rows,
    }


def process(settings) -> dict:
    settings.organize()
    store = make_store(settings)
    target = settings.data / "silver" / settings.backend
    with state(settings.data / "state/ingestion.sqlite") as db:
        batches = db.execute(
            "select bronze_key from batch where backend=? and status='persisted' order by batch_id",
            (settings.backend,),
        ).fetchall()
    if not batches:
        raise ValueError(f"No persisted bronze batches for backend {settings.backend}")

    # Stage through the common store interface, keeping Hadoop S3 dependencies out of local setup.
    with TemporaryDirectory(dir=settings.data) as directory:
        directory = Path(directory)
        input_dir = directory / "bronze"
        input_dir.mkdir()
        for index, batch in enumerate(batches):
            (input_dir / f"{index}.jsonl").write_bytes(store.get(batch["bronze_key"]))
        spark = spark_session()
        try:
            counts = transform(spark, input_dir, directory / "silver")
        finally:
            if (directory / "invalid").exists():
                shutil.copytree(
                    directory / "invalid", settings.data / "quarantine/spark", dirs_exist_ok=True
                )
            spark.stop()
        # Keep the previous snapshot available until the new Parquet write succeeds.
        backup = directory / "previous"
        if target.exists():
            target.rename(backup)
        try:
            (directory / "silver").rename(target)
        except OSError:
            if backup.exists():
                backup.rename(target)
            raise
    LOG.info("event=spark_complete backend=%s counts=%s", settings.backend, counts)
    return counts
