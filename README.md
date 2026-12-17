# GridPulse

GridPulse is a local data engineering portfolio project for studying electricity demand, generation and weather in five U.S. grid regions. It follows each observation from the original API response through validation, warehouse queries, forecasting and a Power BI report.

## Power BI Dashboard

The Executive Overview compares electricity demand, generation and renewable share across five U.S. grid regions. The interactive report has region and UTC date filters, and the Forecast Performance page compares actual and predicted demand.

![GridPulse Executive Overview in Power BI Desktop with electricity demand, generation, renewable share and forecast error charts](docs/images/gridpulse-power-bi-overview.jpg)

For a short demo, select California ISO on **Executive Overview**, compare actual and predicted demand on **Forecast Performance**, then show a successful GridPulse run in Airflow. The live report reads the latest successful publication from local PostgreSQL.

[Open and refresh the report in Power BI Desktop](powerbi/README.md) · [See the end-to-end verification results](docs/testing_report.md)

## What it answers

- When did demand peak, and did those peaks coincide with hot weather?
- How did renewable generation and fuel mix vary by region?
- Which forecasting model performed best on chronological seven-day holdouts?

```mermaid
flowchart LR
    EIA[EIA grid data] --> PY[Python ingestion]
    OM[Open-Meteo ERA5] --> PY
    PY --> RAW[Raw responses and Bronze]
    PY --> Q[Quarantine and batch audit]
    RAW --> S[Spark Silver Parquet]
    S --> PG[(PostgreSQL warehouse)]
    PG --> DBT[dbt Gold marts]
    DBT --> ML[Three demand forecast models]
    ML --> PG
    DBT --> BI[Power BI and CSV exports]
    AF[Airflow] -. orchestrates .-> PY
    AF -. orchestrates .-> DBT
```

## Quick start

Install Python 3.11 and Docker with Compose. On Windows, configure Docker Desktop with its WSL 2 backend. Use the [setup guide](docs/setup_guide.md) for the equivalent Linux/WSL commands and the direct Python entry points.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
docker compose config --quiet
docker compose up -d
docker compose ps
```

Setup creates an ignored `.env` containing generated local credentials. Obtain a free EIA key from the [EIA registration form](https://www.eia.gov/opendata/register.php) and put it after `EIA_API_KEY=` in that file. Weather-only ingestion needs no key.

```powershell
docker compose run --rm worker run --mode backfill
docker compose run --rm worker analytics --start 2024-01-01 --end 2026-01-01
docker compose run --rm worker verify
```

The backfill defaults to 2024 and 2025. Supply end-exclusive `--start` and `--end` overrides to change the range. Region and dataset flags can be repeated. Scheduled Airflow runs are incremental and reread a small recent window for revisions. For manual Airflow backfills, change the `mode` parameter to `backfill` on the GridPulse DAG.

For key-free historical analysis, the [setup guide](docs/setup_guide.md#history-from-official-eia-downloads) shows how to import the EIA's public balance files and build the warehouse and report exports. The API workflow remains available for incremental EIA observations.

## Data and methods

| Layer | Technology | Contents |
| --- | --- | --- |
| Raw and Bronze | Python, Requests, local filesystem or SeaweedFS S3 | Source bytes, provenance, normalized envelopes, quarantine |
| Silver | Apache Spark and Parquet | UTC and typed observations, deduplicated by region, dataset, hour and fuel where applicable |
| Warehouse | PostgreSQL and Psycopg | Regional and calendar dimensions, energy and weather facts, forecast issues and targets |
| Gold | dbt and SQL | Demand, generation, weather and forecast marts |
| Forecasting | Pandas, NumPy, scikit-learn and Statsmodels | Weekly seasonal naive, recursive gradient boosting and daily Holt-Winters |
| Reporting | Power BI Desktop, Power Query and DAX | Five interactive report pages with CSV and PostgreSQL connections |

The EIA data covers CISO, ERCO, MISO, NYIS and PJM. Source energy is in MWh for an hour-ending interval. Equivalent average power in MW is energy divided by one hour. Open-Meteo ERA5 uses one representative grid location per region. See [EIA grid reporting conventions](https://www.eia.gov/electricity/930-content/about.html) and [Open-Meteo historical weather](https://open-meteo.com/en/docs/historical-weather-api).

Model training uses chronological seven-day validation windows and a final seven-day test. Region-level selection uses validation WAPE with MAE as a fallback. Recursive model features use only history and previous predictions. EIA's published target values provide a separate day-ahead benchmark when a holdout is complete. Their source issue times are unavailable in the implemented feed.

## Project files

- [src/gridpulse](src/gridpulse) contains ingestion, Spark, warehouse loading, forecasting and the CLI.
- [warehouse](warehouse), [dbt_gridpulse](dbt_gridpulse) and [analytics](analytics) contain the schema, models, quality checks and 26 business queries.
- [airflow](airflow) and [docker-compose.yml](docker-compose.yml) define local orchestration.
- [powerbi](powerbi) contains the PBIP project, semantic model, report pages and reproducible generation scripts.
- [tests](tests) contains clearly labeled automated fixtures and integration checks.

## Results and documentation

See the [project status](PROJECT_STATUS.md) for acceptance criteria, [testing report](docs/testing_report.md) for observed check results, and [deployment report](docs/deployment_report.md) for host and service verification. The [coverage report](docs/coverage_report.md) records the historical EIA and Open-Meteo observations. The [forecast results](docs/forecast_results.md) show measured seven-day errors for all five regions. Stage results appear in `data/state/results/<backend>` after execution. The verification command writes both JSON and Markdown under `data/state`.

- [Architecture and data flow](docs/architecture.md)
- [Warehouse and field dictionary](docs/data_dictionary.md)
- [Setup and Airflow](docs/setup_guide.md)
- [Power BI refresh and PBIX export](powerbi/README.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Interview preparation](docs/interview_guide.md)

Representative weather stations, source gaps, varying generation fuel coverage, and revision timing affect comparisons. Potential extensions include archived weather forecasts, weather proxies based on population weights and deployment beyond a single machine.
