"""Coordinate source requests, durable batches and resumable ranges."""

import json
import logging
from datetime import UTC, date, datetime, timedelta
from functools import partial
from uuid import uuid4

import requests

from gridpulse.api import SourceError, get_json
from gridpulse.config import Settings, require_env
from gridpulse.sources import eia_pages, weather_rows
from gridpulse.state import finish_batch, state
from gridpulse.storage import make_store
from gridpulse.validation import normalize

LOG = logging.getLogger(__name__)


def chunks(start: date, end: date, days: int):
    if start >= end or days < 1:
        raise ValueError("Ingestion requires a non-empty range and a positive chunk size")
    while start < end:
        stop = min(end, start + timedelta(days=days))
        yield start, stop
        start = stop


def pack(records: list[dict]) -> bytes:
    return "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records).encode()


def ingest_chunk(settings, store, db, session, dataset, region, start, end, key):
    source = "open-meteo" if dataset == "weather" else "eia"

    def source_rows(partition):
        page = 0

        def archive(body: bytes) -> None:
            nonlocal page
            store.put(f"raw/{partition}/page-{page:04}.json", body)
            page += 1

        cfg = settings.pipeline
        get = partial(
            get_json,
            session,
            timeout=cfg["timeout_seconds"],
            retries=cfg["request_retries"],
            archive=archive,
        )
        if dataset == "weather":
            return weather_rows(
                get, cfg["weather_url"], settings.regions[region], start, end, cfg["weather_model"]
            )
        return eia_pages(
            get, cfg["eia_base_url"], key, dataset, region, start, end, cfg["page_size"]
        )

    persist_batch(settings, store, db, source, dataset, region, start, end, source_rows)


def persist_batch(
    settings, store, db, source, dataset, region, start, end, read_rows, batch_id=None
):
    batch_id = batch_id or uuid4().hex
    existing = db.execute("select status from batch where batch_id=?", (batch_id,)).fetchone()
    if existing and existing["status"] == "persisted":
        return
    extracted = datetime.now(UTC).isoformat()
    partition = f"source={source}/dataset={dataset}/region={region}/date={start}/{batch_id}"
    bronze_key = f"bronze/{partition}/records.jsonl"
    db.execute(
        """insert into batch
           (batch_id, source, dataset, region, backend, start_date, end_date, extracted_at, status)
           values (?, ?, ?, ?, ?, ?, ?, ?, 'running')
           on conflict (batch_id) do update
           set status='running', extracted_at=excluded.extracted_at, error=null""",
        (
            batch_id,
            source,
            dataset,
            region,
            settings.backend,
            start.isoformat(),
            end.isoformat(),
            extracted,
        ),
    )
    db.commit()

    accepted, rejected = [], []
    try:
        for row in read_rows(partition):
            original = row.get("_original", row) if isinstance(row, dict) else row
            try:
                clean = normalize(row, dataset, region, start, end)
            except ValueError as exc:
                rejected.append({"batch_id": batch_id, "reason": str(exc), "original": original})
            else:
                accepted.append(
                    {
                        "batch_id": batch_id,
                        "extracted_at": extracted,
                        "original": json.dumps(original, ensure_ascii=False),
                        **clean,
                    }
                )
        store.put(bronze_key, pack(accepted))
        if rejected:
            store.put(f"quarantine/{partition}/records.jsonl", pack(rejected))
        finish_batch(db, batch_id, len(accepted) + len(rejected), len(rejected), bronze_key)
        if not accepted:
            db.execute("update batch set error='No valid records' where batch_id=?", (batch_id,))
        db.commit()
    except Exception as exc:
        db.rollback()
        db.execute(
            "update batch set status='failed', error=? where batch_id=?",
            (type(exc).__name__, batch_id),
        )
        db.commit()
        raise
    LOG.info(
        "event=batch_persisted batch=%s dataset=%s region=%s backend=%s accepted=%d rejected=%d",
        batch_id,
        dataset,
        region,
        settings.backend,
        len(accepted),
        len(rejected),
    )
    if not accepted:
        raise SourceError(f"No valid records for {dataset}/{region}, {start} to {end}")


def ingest(
    settings: Settings,
    datasets: list[str],
    regions: list[str],
    start: date | None,
    end: date | None,
    *,
    incremental: bool,
) -> None:
    settings.organize()
    store = make_store(settings)
    cfg = settings.pipeline
    # Missing EIA credentials must not prevent explicitly requested weather-only runs.
    key = require_env("EIA_API_KEY") if set(datasets) - {"weather"} else ""
    if end is None:
        end = (
            datetime.now(UTC).date() - timedelta(days=cfg["publication_delay_days"])
            if incremental
            else date.fromisoformat(cfg["end"])
        )
    failures = []
    with state(settings.data / "state/ingestion.sqlite") as db, requests.Session() as session:
        for dataset in datasets:
            for region in regions:
                interval_start = start or date.fromisoformat(cfg["start"])
                if incremental and start is None:
                    row = db.execute(
                        "select end_date from watermark where backend=? and dataset=? and region=?",
                        (settings.backend, dataset, region),
                    ).fetchone()
                    if row:
                        interval_start = max(
                            interval_start,
                            date.fromisoformat(row["end_date"])
                            - timedelta(days=cfg["lookback_days"]),
                        )
                    else:
                        failures.append(f"{dataset}/{region} needs an initial backfill or --start")
                        continue
                    if interval_start >= end:
                        continue
                for first, last in chunks(interval_start, end, cfg["chunk_days"]):
                    if (
                        not incremental
                        and db.execute(
                            """select 1 from batch where backend=? and dataset=? and region=?
                           and start_date=? and end_date=? and source=? and status='persisted'""",
                            (
                                settings.backend,
                                dataset,
                                region,
                                first.isoformat(),
                                last.isoformat(),
                                "open-meteo" if dataset == "weather" else "eia",
                            ),
                        ).fetchone()
                    ):
                        continue
                    try:
                        ingest_chunk(
                            settings, store, db, session, dataset, region, first, last, key
                        )
                    except SourceError as exc:
                        failures.append(f"{dataset}/{region}: {exc}")
                        break
    if failures:
        raise SourceError("; ".join(failures))
