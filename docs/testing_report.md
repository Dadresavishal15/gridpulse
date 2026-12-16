# Testing report

## Python and SQL

- **49 passed** in the latest pytest run on Windows with Python 3.11.9. This includes 48 unit cases and one end-to-end fixture run. `ruff check .`, `ruff format --check .` and `pip check` passed. The added regression test verifies that any API key echoed by a source is redacted before archival.
- The synthetic integration repeated the historical and incremental paths, tested Parquet deduplication and PostgreSQL upserts, built and tested dbt, trained all models, and verified 10 export tables and 26 SQL queries. Its data and metrics were used only for testing.
- The live run archived original EIA and Open-Meteo source data, converted 1,044,147 Bronze rows into 1,043,787 unique Silver rows, and built the warehouse, forecasts and exports. The first large load hit a JVM heap limit while reading a fuel partition into the driver. The bounded projection and repartitioning completed the full retry.
- A live PostgreSQL check found equal total and distinct fact-key counts across demand, net generation, fuel and weather. For CISO December 2025 demand, `EXPLAIN (ANALYZE, BUFFERS)` used the demand primary-key bitmap index and returned 744 rows in 1.343 ms on this host.
- All 26 business queries executed against the live Gold marts. The [query inventory and returned row counts](results/analytics.json) and the [10 analytical exports](results/export.json) record the resulting evidence.
- An isolated authenticated EIA check accepted all 120 demand region-hours for December 31, 2025 across the five regions. California's published demand forecast, net generation and fuel generation also returned archiveable records. An explicit-date California demand increment moved the isolated checkpoint to January 1, 2026 UTC. The full default-lookback run hit read timeouts. These checks left the historical warehouse and its checkpoints intact.

## dbt

`dbt debug`, `dbt compile`, `dbt build`, `dbt test` and `dbt docs generate` completed against the live warehouse. There were 13 models and 39 data tests. The live data tests returned 37 passes, two warnings and zero errors. Freshness warned on the historical demand window for all five regions. The continuity test found nine transitions over missing demand hours, which are described by exact UTC ranges in the [coverage result](results/coverage.json).

The fixture dbt run returned 38 passes, one expected historical freshness warning and zero errors. An initial debug run found the database connection valid but lacked Git. The final debug run passed all checks with portable Git 2.51.0.

## Power BI

Project wiring confirmed five report pages, 55 visuals, 10 semantic model tables and 53 DAX measures. The schema check validated 66 declared JSON documents against Microsoft’s published definitions. Desktop execution remains a separate acceptance check.

[Live source coverage](coverage_report.md) · [Forecast scores](forecast_results.md) · [Deployment evidence](deployment_report.md)
