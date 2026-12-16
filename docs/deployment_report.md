# Local deployment verification

| Component | Observed state |
| --- | --- |
| Host | Windows build 26300, Intel Core i5-1145G7, 8 logical processors, 15.4 GiB RAM and about 94 GiB initially free on C: |
| Python | Portable Python 3.11.9 and an isolated virtual environment installed in the workspace |
| Java and Spark | Temurin Java 17, Spark 3.5.8 and native Hadoop filesystem helpers ran the live Silver job on Windows |
| PostgreSQL | PostgreSQL 16.13 started on localhost from an isolated workspace cluster. The live and fixture databases are separate. The live database retained 1,043,787 distinct fact rows |
| Live data | EIA balance files and Open-Meteo API observations processed through Spark, PostgreSQL, dbt, forecasting and analytical exports |
| Verification | The isolated fixture rerun, live SQL query plan verification, dbt documentation generation and native analytical exports completed |
| Storage | The filesystem and native SeaweedFS 4.22 integration verified. Separate loopback-only SeaweedFS processes avoided the Windows Unix-socket startup failure. S3 round trip and a live 24-hour CISO weather extract produced 24 Silver Parquet rows |
| Docker | The seven-service Compose YAML passed its official specification validator and Docker Compose v2.39.4 `config --quiet`. `docker compose ps` found no Docker Engine pipe. WSL was unavailable, so a clean container deployment remains pending |
| Git | Portable Git 2.51.0 initialized the local repository and passed the final dbt dependency check |
| Airflow | DAG code and Compose services are present. DAG import from the deployed image, scheduled and manual execution and retry recovery remain pending |
| Power BI | PBIP structure, schema and binding checks passed. Power BI Desktop refresh, a PBIX copy and screenshots remain pending |

Native runtimes and database files are under the ignored `.tools` directory. The CSVs for Desktop are in `data/exports`. The verification processes used localhost and stopped their temporary database servers after the checks. No remote repository or report was published.

[Host setup instructions](setup_guide.md) · [Testing report](testing_report.md)
