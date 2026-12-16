import json
from datetime import UTC, date, datetime
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import pytest
import requests

from gridpulse.api import SourceError, get_json, retry_after
from gridpulse.sources import WEATHER_FIELDS, eia_pages, weather_rows
from gridpulse.validation import normalize, number, utc_hour

START, END = date(2024, 1, 1), date(2024, 1, 2)
EIA = {"response": {"total": "1", "data": [{"period": "2024-01-01T00"}]}}
DEMAND = {
    "period": "2024-01-01T00",
    "respondent": "CISO",
    "type": "D",
    "value-units": "megawatthours",
    "value": "234",
}


def response(status=200, payload=EIA, headers=None):
    result = Mock(status_code=status, headers=headers or {}, content=json.dumps(payload).encode())
    result.json.return_value = payload
    return result


def test_get_preserves_exact_body():
    request = Mock()
    request.get.return_value = response()
    request.get.return_value.content = b' { "response": {"total":"1"} } '
    raw = []
    assert (
        get_json(request, "https://example.test", {}, timeout=3, retries=0, archive=raw.append)
        == EIA
    )
    assert raw == [request.get.return_value.content]


def test_get_redacts_echoed_api_key_before_archiving():
    request = Mock()
    request.get.return_value = response(payload={**EIA, "request": {"api_key": "fixture-token"}})
    raw = []
    payload = get_json(
        request,
        "https://example.test",
        {"api_key": "fixture-token"},
        timeout=3,
        retries=0,
        archive=raw.append,
    )
    assert b"fixture-token" not in raw[0]
    assert payload == {**EIA, "request": {"api_key": "[REDACTED]"}}


def test_rate_limit_respects_retry_after():
    request = Mock()
    request.get.side_effect = [response(429, headers={"Retry-After": "7"}), response()]
    delays = []
    get_json(
        request,
        "https://example.test",
        {},
        timeout=3,
        retries=1,
        archive=Mock(),
        sleep=delays.append,
    )
    assert delays == [7]


def test_timeouts_use_exponential_backoff():
    request = Mock()
    request.get.side_effect = [requests.Timeout("contains URL"), response(503), response()]
    delays = []
    get_json(
        request,
        "https://example.test",
        {},
        timeout=3,
        retries=2,
        archive=Mock(),
        sleep=delays.append,
    )
    assert delays == [1, 2]


def test_authentication_errors_do_not_retry_or_show_params():
    request = Mock()
    request.get.return_value = response(403)
    with pytest.raises(SourceError, match="^HTTP 403$"):
        get_json(
            request,
            "https://example.test",
            {"api_key": "fixture-token"},
            timeout=3,
            retries=4,
            archive=Mock(),
        )
    assert request.get.call_count == 1


def test_malformed_json_still_archives_body():
    request = Mock()
    request.get.return_value = response()
    request.get.return_value.json.side_effect = ValueError
    raw = Mock()
    with pytest.raises(SourceError, match="invalid JSON"):
        get_json(request, "https://example.test", {}, timeout=3, retries=0, archive=raw)
    raw.assert_called_once()


@pytest.mark.parametrize(
    "header, expected",
    [
        (None, 0),
        ("bad", 0),
        ("-10", 0),
        ("3", 3),
    ],
)
def test_retry_after_formats(header, expected):
    assert retry_after(header) == expected


def test_pagination_uses_offset_deterministically():
    getter = Mock(
        side_effect=[
            {"response": {"total": 3, "data": [{"i": 0}, {"i": 1}]}},
            {"response": {"total": 3, "data": [{"i": 2}]}},
        ]
    )
    assert list(
        eia_pages(
            getter, "https://example.test", "fixture", "fuel_generation", "CISO", START, END, 2
        )
    ) == [{"i": 0}, {"i": 1}, {"i": 2}]
    assert [call.args[1]["offset"] for call in getter.call_args_list] == [0, 2]
    assert getter.call_args.args[1]["end"] == "2024-01-01T23"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"response": {}},
        {"response": {"total": 2, "data": []}},
        {"response": {"total": 1, "data": {}}},
    ],
)
def test_invalid_pagination_fails(payload):
    with pytest.raises(SourceError):
        list(
            eia_pages(
                Mock(return_value=payload),
                "https://example.test",
                "fixture",
                "demand",
                "CISO",
                START,
                END,
                2,
            )
        )


def weather_payload(**updates):
    return {
        "latitude": 38.5,
        "longitude": -121.5,
        "utc_offset_seconds": 0,
        "hourly_units": {name: units for name, (_, units) in WEATHER_FIELDS.items()},
        "hourly": {"time": ["2024-01-01T00:00"], **{name: [1] for name in WEATHER_FIELDS}},
        **updates,
    }


def test_weather_accepts_optional_solar():
    payload = weather_payload()
    del payload["hourly"]["shortwave_radiation"]
    rows = list(
        weather_rows(
            Mock(return_value=payload),
            "https://example.test",
            {"latitude": 0, "longitude": 0},
            START,
            END,
            "era5",
        )
    )
    assert normalize(rows[0], "weather", "CISO", START, END)["solar_wm2"] is None


def test_weather_rejects_mismatched_arrays():
    payload = weather_payload()
    payload["hourly"]["temperature_2m"] = []
    with pytest.raises(SourceError, match="array or unit"):
        list(
            weather_rows(
                Mock(return_value=payload),
                "https://example.test",
                {"latitude": 0, "longitude": 0},
                START,
                END,
                "era5",
            )
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("value", "NaN"),
        ("value", True),
        ("value", -1),
        ("value", None),
        ("period", "2024-01-02T00"),
        ("period", "2024-01-01T00:30"),
        ("respondent", "ERCO"),
        ("type", "NG"),
        ("value-units", "MW"),
    ],
)
def test_demand_quarantine_reasons(field, value):
    with pytest.raises(ValueError):
        normalize({**DEMAND, field: value}, "demand", "CISO", START, END)


def test_demand_and_generation_units():
    assert normalize(DEMAND, "demand", "CISO", START, END)["value_mwh"] == 234
    net = {**DEMAND, "type": "NG", "value": "-12"}
    assert normalize(net, "net_generation", "CISO", START, END)["value_mwh"] == -12


def test_fall_back_preserves_both_utc_hours():
    stamps = [utc_hour("2024-11-03T01:00-04:00"), utc_hour("2024-11-03T01:00-05:00")]
    assert stamps[1] - stamps[0] == datetime.resolution * 3_600_000_000
    assert [t.astimezone(ZoneInfo("America/New_York")).fold for t in stamps] == [0, 1]
    assert all(t.tzinfo is UTC for t in stamps)


@pytest.mark.parametrize("value", ["inf", "nan", True, {}])
def test_reject_nonfinite_or_non_numeric(value):
    with pytest.raises(ValueError):
        number(value)
