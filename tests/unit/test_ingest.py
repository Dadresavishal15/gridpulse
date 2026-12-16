import json
from datetime import date, timedelta

import pytest

from gridpulse.api import SourceError
from gridpulse.coverage import gap_ranges
from gridpulse.ingest import chunks, ingest
from gridpulse.sources import WEATHER_FIELDS
from gridpulse.state import state
from gridpulse.storage import LocalStore
from gridpulse.validation import utc_hour

START, END = date(2024, 1, 1), date(2024, 1, 3)


def test_config_loads_all_regions(settings):
    assert set(settings.regions) == {"CISO", "ERCO", "PJM", "MISO", "NYIS"}
    assert settings.pipeline["publication_delay_days"] > 0


def test_local_object_updates_are_atomic(tmp_path):
    store = LocalStore(tmp_path)
    store.put("a/b/c.json", b"first")
    store.put("a/b/c.json", b"second")
    assert store.get("a/b/c.json") == b"second"
    assert [path.name for path in (tmp_path / "a/b").iterdir()] == ["c.json"]


def test_chunk_boundaries_are_end_exclusive():
    assert list(chunks(START, END, 1)) == [
        (START, START + timedelta(days=1)),
        (START + timedelta(days=1), END),
    ]


def test_reject_empty_backfill():
    with pytest.raises(ValueError, match="non-empty"):
        list(chunks(START, START, 1))


def weather(get, _url, _region, first, _last, _model):
    body = {
        "time": f"{first}T00:00",
        "latitude": 38.5,
        "longitude": -121.5,
        **dict.fromkeys(WEATHER_FIELDS, 1),
    }
    get("https://fixture.test", {})
    yield body
    yield {**body, "relative_humidity_2m": 500}


def test_backfill_resume_quarantine_and_duplicate_request(settings, monkeypatch):
    calls = []
    settings.pipeline["chunk_days"] = 1
    monkeypatch.setattr("gridpulse.ingest.weather_rows", weather)

    def fetch(_session, _url, _params, archive, **_):
        calls.append(1)
        if len(calls) == 2:
            raise SourceError("fixture failure")
        archive(b'{"fixture":true}')
        return {}

    monkeypatch.setattr("gridpulse.ingest.get_json", fetch)

    def run():
        ingest(settings, ["weather"], ["CISO"], START, END, incremental=False)

    with pytest.raises(SourceError):
        run()
    with state(settings.data / "state/ingestion.sqlite") as db:
        assert db.execute("select end_date from watermark").fetchone()[0] == "2024-01-02"
    run()
    run()
    assert len(calls) == 3
    with state(settings.data / "state/ingestion.sqlite") as db:
        assert db.execute("select end_date from watermark").fetchone()[0] == END.isoformat()
        assert db.execute("select sum(rejected) from batch").fetchone()[0] == 2
    files = list((settings.data / "quarantine").rglob("*.jsonl"))
    assert len(files) == 2
    assert json.loads(files[0].read_text())["reason"] == "Humidity is out of range"
    assert len(list((settings.data / "raw").rglob("page-*.json"))) == 2


def test_empty_batch_keeps_checkpoint_unset(settings, monkeypatch):
    monkeypatch.setattr("gridpulse.ingest.weather_rows", lambda *args: iter([{}]))
    with pytest.raises(SourceError, match="No valid records"):
        ingest(settings, ["weather"], ["CISO"], START, END, incremental=False)
    with state(settings.data / "state/ingestion.sqlite") as db:
        assert db.execute("select count(*) from watermark").fetchone()[0] == 0
        assert tuple(db.execute("select status, rejected from batch").fetchone()) == ("failed", 1)


def test_missing_timestamps_compress_into_ranges():
    hours = [utc_hour("2024-01-01T00"), utc_hour("2024-01-01T01"), utc_hour("2024-01-01T03")]
    assert gap_ranges(hours) == [
        {"start": "2024-01-01T00:00:00+00:00", "end_exclusive": "2024-01-01T02:00:00+00:00"},
        {"start": "2024-01-01T03:00:00+00:00", "end_exclusive": "2024-01-01T04:00:00+00:00"},
    ]
