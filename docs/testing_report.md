# Testing report

## Python and SQL

- **49 passed** in the latest full test run in Docker with Python 3.11. This includes 48 unit cases and one end-to-end fixture run using a disposable PostgreSQL database. The Windows unit-only rerun passed all 48 cases with a workspace-local pytest temporary path. `ruff check .`, `ruff format --check .` and `pip check` passed. The added regression test verifies that any API key echoed by a source is redacted before archival.
- The synthetic integration repeated the historical and incremental paths, tested Parquet deduplication and PostgreSQL upserts, built and tested dbt, trained all models, and verified 10 export tables and 26 SQL queries. Its data and metrics were used only for testing.
- The live run archived original EIA and Open-Meteo source data, converted 1,044,147 Bronze rows into 1,043,787 unique Silver rows, and built the warehouse, forecasts and exports. The first large load hit a JVM heap limit while reading a fuel partition into the driver. The bounded projection and repartitioning completed the full retry.
- A live PostgreSQL check found equal total and distinct fact-key counts across demand, net generation, fuel and weather. For CISO December 2025 demand, `EXPLAIN (ANALYZE, BUFFERS)` used the demand primary-key bitmap index and returned 744 rows in 1.343 ms on this host.
- All 26 business queries executed against the live Gold marts. The [query inventory and returned row counts](results/analytics.json) and the [10 analytical exports](results/export.json) record the resulting evidence.
- The live EIA retry copied the historical checkpoints into an isolated workspace and applied the default three-day lookback. It read December 29, 2025 through January 2, 2026 UTC, end exclusive, and advanced all 20 checkpoints. The run accepted 480 demand, 480 published forecast, 480 net generation and 3,936 fuel generation records with zero quarantines. California fuel generation required a separate retry at 250 records per page after EIA timeouts. The historical warehouse and its checkpoints were unchanged.

## dbt

`dbt debug`, `dbt compile`, `dbt build`, `dbt test` and `dbt docs generate` completed against the live warehouse. There were 13 models and 39 data tests. The live data tests returned 37 passes, two warnings and zero errors. Freshness warned on the historical demand window for all five regions. The continuity test found nine transitions over missing demand hours, which are described by exact UTC ranges in the [coverage result](results/coverage.json).

The fixture dbt run returned 38 passes, one expected historical freshness warning and zero errors. An initial debug run found the database connection valid but lacked Git. The final debug run passed all checks with portable Git 2.51.0.

## Docker and Airflow

The isolated Compose stack passed its health and local S3 round-trip checks. The optional CLI worker image built, and its GridPulse help entry point exited successfully. Airflow registered the GridPulse DAG with zero import errors. Both the manual backfill and the scheduler-created incremental run finished successfully with nine completed tasks each. The incremental ingestion task passed on its automatic second attempt after the isolated configuration was restored. A subsequent SQL audit found 1,045,131 facts matching the Silver row count and zero duplicate natural keys across the four fact tables.

For daily operation, Airflow registered the next 10:00 UTC run and loaded the final PostgreSQL publication task. The live incremental run covering January 2, 2026 passed all ten tasks. The ingest task recovered on its second attempt. After the run, the corrected publisher populated ten independent snapshot tables and exposed them through read-only reporting views. The published snapshot includes 120 new hourly demand observations dated January 2. The full Docker suite passed all 49 tests, including a dbt rebuild while the previous snapshot remained readable. The one-minute interval was saved in Desktop and applied to all five pages. PostgreSQL recorded the Mashup Engine querying the new publication without a manual Refresh action.

## Power BI

Project wiring confirmed five pages, 60 visual containers, 10 semantic model tables and 53 DAX measures. All 71 files with declared JSON schemas passed validation. Desktop imported the latest ten Airflow CSVs. I reopened the saved PBIX and verified all five pages rendered with the embedded model. California ISO, UTC start date, and gradient boosting selections changed their corresponding charts or KPIs. I captured the Executive Overview in the local Power BI delivery folder.

[Live source coverage](coverage_report.md) · [Forecast scores](forecast_results.md) · [Deployment evidence](deployment_report.md)
