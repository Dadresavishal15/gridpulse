"""Commit batch manifests and checkpoints only after object writes succeed."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
create table if not exists batch (
    batch_id text primary key,
    source text not null, dataset text not null, region text not null, backend text not null,
    start_date text not null, end_date text not null, extracted_at text not null,
    received integer not null default 0, accepted integer not null default 0,
    rejected integer not null default 0, bronze_key text,
    status text not null check (status in ('running','persisted','failed')),
    error text
);
create index if not exists batch_range on batch (backend, dataset, region, start_date, end_date);
create table if not exists watermark (
    backend text, dataset text, region text, end_date text not null,
    primary key (backend, dataset, region)
);
"""


@contextmanager
def state(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        connection.executescript(SCHEMA)
        with connection:
            yield connection
    finally:
        connection.close()


def finish_batch(db, batch_id: str, received: int, rejected: int, key: str) -> None:
    accepted = received - rejected
    db.execute(
        """update batch set received=?, accepted=?, rejected=?, bronze_key=?, status=?
           where batch_id=?""",
        (received, accepted, rejected, key, "persisted" if accepted else "failed", batch_id),
    )
    if accepted:
        db.execute(
            """insert into watermark
               select backend, dataset, region, end_date from batch where batch_id=?
               on conflict (backend, dataset, region) do update
               set end_date=max(watermark.end_date, excluded.end_date)""",
            (batch_id,),
        )
