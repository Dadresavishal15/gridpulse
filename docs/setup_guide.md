# Local setup

## Requirements

Use Python 3.11, Git, Docker Engine with Compose, and Power BI Desktop for report verification. On Windows, install Docker Desktop with WSL 2 and enable the optional Windows features it requests. For direct Spark execution install Java 17. The Compose images include the Java runtime. [Docker Desktop requirements](https://docs.docker.com/desktop/setup/install/windows-install/) · [Spark runtime requirements](https://spark.apache.org/docs/3.5.8/)

## Windows PowerShell

From the project root run the setup script. It creates the virtual environment and generates a local database password, S3 credentials and an Airflow signing secret once. Existing settings are preserved.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
.\.venv\Scripts\python.exe -m pytest -v --basetemp .tools/pytest-run
docker compose config --quiet
docker compose up -d
docker compose ps
```

PowerShell users with Python 3.11 and no Python launcher can pass `-Python C:\path\to\python.exe` to the setup script.

If you run Spark directly on Windows, set `JAVA_HOME` to Java 17, set `HADOOP_HOME` to a directory containing the Windows Hadoop helpers in its `bin` subdirectory, and add that `bin` directory to `PATH`. The native check used the Hadoop 3.3.5 helpers documented by Microsoft's Spark team. [Windows Spark build instructions](https://github.com/dotnet/spark/blob/main/docs/building/windows-instructions.md)

## Linux or WSL 2

```bash
sh scripts/setup.sh
.venv/bin/python -m pytest -v
docker compose config --quiet
docker compose up -d
docker compose ps
```

Run the setup script as your normal user. On Linux it records your UID for bind-mounted files. To stop the services while retaining named volumes use `docker compose down`. Inspect service logs with `docker compose logs --tail 100`.

## Source access and storage

Request a key independently through the [official EIA form](https://www.eia.gov/opendata/register.php) and set `EIA_API_KEY` in the local `.env`. Keep `STORAGE_BACKEND=local` for the filesystem or use `s3` for SeaweedFS. Compose overrides the S3 endpoint for its worker. A direct invocation uses the endpoint from your `.env`. Backfill checkpoints are scoped to the selected backend.

```bash
docker compose run --rm worker ingest --dataset weather --region CISO --start 2024-01-01 --end 2024-01-15
docker compose run --rm worker run --mode backfill --start 2024-01-01 --end 2026-01-01
docker compose run --rm worker run --mode incremental
docker compose run --rm worker analytics --start 2024-01-01 --end 2026-01-01
docker compose run --rm worker verify
```

Use `--dataset` and `--region` multiple times to select subsets. The 2024–2025 full backfill covers 17,544 expected UTC hours per region and dataset. For direct host execution, use `python -m gridpulse.cli` inside the virtual environment in place of `docker compose run --rm worker`.

### History from official EIA downloads

The balance file import provides a key-free route to the 2024–2025 historical analysis. Download the 2024 and 2025 six-month balance files plus July–December 2023 to cover the start of the UTC window, then place them under `data/eia-bulk`. The adjacent file contributes only the hours falling inside the requested range. [EIA bulk download instructions](https://www.eia.gov/electricity/930-content/about.html)

```powershell
New-Item -ItemType Directory -Force data/eia-bulk | Out-Null
$periods = '2023_Jul_Dec', '2024_Jan_Jun', '2024_Jul_Dec', '2025_Jan_Jun', '2025_Jul_Dec'
foreach ($period in $periods) {
    $name = "EIA930_BALANCE_$period.csv"
    $file = "data/eia-bulk/$name"
    if (Test-Path -LiteralPath $file) { continue }
    curl.exe --fail --location --retry 3 "https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/$name" -o "$file.partial"
    if ($LASTEXITCODE -ne 0) { throw "Could not download $name" }
    Move-Item -LiteralPath "$file.partial" -Destination $file
}
$files = Get-ChildItem data/eia-bulk -Filter 'EIA930_BALANCE_*.csv' | Select-Object -ExpandProperty FullName
python -m gridpulse.cli import-eia @files
python -m gridpulse.cli ingest --dataset weather
python -m gridpulse.cli process
python -m gridpulse.cli load
python -m gridpulse.cli dbt build
python -m gridpulse.cli forecast
python -m gridpulse.cli dbt build
python -m gridpulse.cli coverage
python -m gridpulse.cli analytics
python -m gridpulse.cli export
python -m gridpulse.cli verify
```

On Linux, download the same URLs with `curl` and pass the downloaded paths to `python -m gridpulse.cli import-eia data/eia-bulk/EIA930_BALANCE_*.csv`. The [verified file manifest](results/import-eia.json) records the checksums used in this run.

## Airflow

Open [the local Airflow UI](http://localhost:8080). The development user is `gridpulse`. Read the locally generated Simple Auth Manager password privately from `/opt/airflow/simple_auth_manager_passwords.json.generated` inside the API service. Keep it out of shared logs and screenshots.

Open the `gridpulse` DAG and trigger an initial run with mode `backfill`. Supply dates or accept the project defaults. Unpause the DAG after the initial run. Scheduled executions use mode `incremental` and the configured `GRIDPULSE_SCHEDULE` in UTC. The default is 10:00 UTC daily. Keep Docker running at the scheduled time. Each step logs attempts in Airflow and writes local execution status. The final task publishes the PostgreSQL snapshot read by the [local Power BI DirectQuery project](../powerbi/README.md#automatic-local-directquery-refresh). Run CLI writes while the DAG is idle.

Check task imports with `docker compose exec airflow-dag-processor airflow dags list-import-errors`. Review the most recent outputs via `docker compose run --rm worker verify`.

## Development checks

```bash
docker compose run --rm worker dbt debug
docker compose run --rm worker dbt compile
docker compose run --rm worker dbt build
docker compose run --rm worker dbt test
docker compose run --rm worker dbt "docs generate"
```

To run the fixture integration locally, configure `POSTGRES_DB` to a dedicated existing database whose name starts with `gridpulse_test`, set `GRIDPULSE_INTEGRATION=1`, set `JAVA_HOME` and run `python -m pytest -v tests/integration`. The fixture is synthetic and uses an isolated workspace. It exercises repeated backfills, revisions, warehousing, dbt, forecasting and all 26 queries.

For isolated Compose testing, use a distinct project name and unused host ports, such as `docker compose -p gridpulse_verify up -d` after setting different `POSTGRES_PORT`, `S3_PORT` and `AIRFLOW_PORT`. Use a separate checkout for bind-mounted outputs. Existing volumes retain their data.

## Power BI

Run the export step and open `powerbi/GridPulse.pbip` in Power BI Desktop. Follow the [Power BI project guide](../powerbi/README.md) to choose the data source, verify filtering and save a PBIX file.
