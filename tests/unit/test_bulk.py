import csv
from datetime import date

from gridpulse.bulk import FUEL_PREFIX, HOUR, METRICS, REGION, import_balances
from gridpulse.coverage import coverage
from gridpulse.state import state


def test_official_balance_format_preserves_provenance_and_replays(settings):
    source = settings.root / "EIA930_BALANCE_fixture.csv"
    plain_solar = FUEL_PREFIX + "Solar without Integrated Battery Storage"
    stored_solar = FUEL_PREFIX + "Solar with Integrated Battery Storage"
    with source.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            [REGION, HOUR, *METRICS.values(), plain_solar, stored_solar, "Demand (MW) (Imputed)"],
        )
        writer.writeheader()
        writer.writerow(
            {
                REGION: "CISO",
                HOUR: "01/01/2024 12:00:00 AM",
                "Demand (MW)": "100",
                "Demand Forecast (MW)": "130",
                "Net Generation (MW)": "90",
                plain_solar: "60",
                stored_solar: "10",
                "Demand (MW) (Imputed)": "999",
            }
        )
    start, end = date(2024, 1, 1), date(2024, 1, 2)
    for _ in range(2):
        import_balances(settings, [source], start, end)
    with state(settings.data / "state/ingestion.sqlite") as db:
        assert db.execute("select count(*) from batch").fetchone()[0] == 4
        bronze = db.execute(
            "select bronze_key from batch where dataset='fuel_generation'"
        ).fetchone()[0]
    import json

    row = json.loads((settings.data / bronze).read_text(encoding="utf-8"))
    original = json.loads(row["original"])
    assert row["fuel"] == "SUN" and row["value_mwh"] == 70
    assert original["csv_line"] == 2
    assert (settings.data / original["raw_key"]).read_bytes() == source.read_bytes()
    report = coverage(settings, start, end, layer="bronze")
    assert [item["observed"] for item in report["datasets"]["demand"]] == [1, 0, 0, 0, 0]
