# Local deployment verification

| Component | Observed state |
| --- | --- |
| Host | Windows build 26300, Intel Core i5-1145G7, 8 logical processors, 15.4 GiB RAM and about 94 GiB initially free on C: |
| Python | Portable Python 3.11.9 and an isolated virtual environment installed in the workspace |
| Java and Spark | Temurin Java 17, Spark 3.5.8 and native Hadoop filesystem helpers ran the live Silver job on Windows |
| PostgreSQL | PostgreSQL 16.13 started on localhost from an isolated workspace cluster. The live and fixture databases are separate. The live database retained 1,043,787 distinct fact rows |
| Live data | EIA balance files and Open-Meteo API observations processed through Spark, PostgreSQL, dbt, forecasting and analytical exports |
| Verification | The isolated fixture rerun, live SQL query plan verification, dbt documentation generation and native analytical exports completed |
| Storage | The filesystem and native SeaweedFS 4.22 integration verified. Separate loopback-only SeaweedFS processes avoided the Windows Unix-socket startup failure. S3 round trip and a live 24-hour CISO weather extract produced 24 Silver Parquet rows. A separate S3 put/get/delete round trip also passed inside the isolated Compose stack |
| Docker | Compose v2.39.4 accepted `config --quiet`, and the pinned PostgreSQL, SeaweedFS, Airflow and Python tags list Linux amd64 images. Docker Desktop 4.103.0 installed in per-user mode, and the Microsoft Store installed WSL 3.0.1. Windows enabled Virtual Machine Platform and WSL with restart required. After the Windows restart, the Docker WSL 2 distribution started and Linux engine 29.10.2 responded |
| Git | Portable Git 2.51.0 initialized the local repository and passed the final dbt dependency check |
| Airflow | Airflow 3.1.8 started in Docker with Python 3.11.15 and Java 17. Database migration exited zero, the API, scheduler, and DAG processor became healthy, and GridPulse registered with zero import errors. The manual live backfill from December 29, 2025 through January 1, 2026 UTC (end exclusive) passed all nine tasks on their first attempts against a copy of the historical inputs and new Docker volumes. It produced 1,043,787 Silver rows and ten Power BI CSVs. A temporarily accelerated schedule and a historical publication cutoff exercised incremental mode in the isolated Compose project. The scheduler-created run entered retry after the verification copy of the pipeline configuration was temporarily moved. Airflow retried automatically after five minutes with the configuration restored. All nine tasks succeeded. The run accepted 5,376 EIA rows with zero quarantined, produced 1,045,131 unique Silver rows, and exported all ten Power BI CSVs. The isolated test schedule was disabled after the check |
| Power BI | Microsoft Store installed Power BI Desktop 2.161.732.0. The ten local CSV exports were loaded and applied in Desktop, and the Executive Overview displayed populated metrics and charts. The refreshed five-page PBIP was saved at `artifacts/powerbi-local-refresh/GridPulse.pbip`. Desktop also saved `artifacts/powerbi-local-refresh/GridPulse.pbix` with an embedded data model |

Native runtimes and database files are under the ignored `.tools` directory. The CSVs for Desktop are in `data/exports`. The verification processes used localhost and stopped their temporary database servers after the checks. No remote repository or report was published.

[Host setup instructions](setup_guide.md) · [Testing report](testing_report.md)
