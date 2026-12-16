# Remaining acceptance checks

1. Obtain the free key from the [official EIA form](https://www.eia.gov/opendata/register.php) and configure `EIA_API_KEY` in the ignored `.env`. Run `python -m gridpulse.cli ingest --dataset demand --region CISO --start 2024-01-01 --end 2024-01-15` to confirm the live API schema. Then verify the authenticated incremental workflow. The official balance file history, warehouse and forecasts have already been verified.
2. Install and start [Docker Desktop with WSL 2](https://docs.docker.com/desktop/setup/install/windows-install/) or use a Linux host with Docker Engine. Run the isolated Compose startup described in the setup guide. Check Airflow imports, a manual backfill, an incremental schedule, task retries and failure recovery. The Compose definition and the native S3 data flow have already been verified.
3. Install or open [Power BI Desktop](https://learn.microsoft.com/power-bi/fundamentals/desktop-get-the-desktop), open `powerbi/GridPulse.pbip`, select the `data/exports` directory and refresh each page. Check the region, date and model filters before saving a PBIX or capturing screenshots.

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the verified criteria and [setup instructions](docs/setup_guide.md) for fresh local commands.
