# Architecture decisions

- Use end-exclusive UTC ranges through the pipeline. EIA grid observations use the hour ending convention. Open-Meteo instantaneous readings join at the same UTC boundary. Its hourly precipitation and radiation describe the preceding interval.
- Preserve API bodies and source rows in durable bronze storage. Keep observed gaps visible. Store local development checkpoints separately from disposable compute.
- Use the EIA-reported MWh over one-hour intervals for energy sums. Equivalent hourly average MW is MWh divided by one hour. Fuel totals can differ from reported net generation, so expose the renewable share of classified fuel generation with a documented denominator.
- Use Spark in local mode to demonstrate the processing model on one computer. The data volume fits a single machine.
- Evaluate recursive forecasts from known history only. Store EIA target values separately because the endpoint does not supply a verified forecast issue timestamp.
- Default historical window is 2024-01-01 through 2026-01-01 exclusive, with daily incremental processing delayed by seven days for source availability.
- Support a historical import from the EIA's official public EIA-930 balance CSVs while the API key is pending. Keep the official API workflow for credentialed ingestion. Retain the CSV bytes, checksums and row locations, use the original reported values, and exclude the publisher's imputed or adjusted columns.
- Fold source solar and wind storage subtypes into their fuel families when importing CSVs. Early 2024 files combine hydro and pumped storage within the hydro field. Later files identify pumped storage separately.

## Official references

- [EIA API v2](https://www.eia.gov/opendata/documentation.php)
- [EIA grid monitor conventions](https://www.eia.gov/electricity/930-content/about.html)
- [Open-Meteo historical API](https://open-meteo.com/en/docs/historical-weather-api)
- [Spark 3.5.8 runtime compatibility](https://spark.apache.org/docs/3.5.8/)
- [Airflow 3.1.8 Python compatibility](https://airflow.apache.org/docs/apache-airflow/3.1.8/start/index.html)
- [dbt Python compatibility](https://docs.getdbt.com/faqs/Core/install-python-compatibility)
- [Microsoft PBIP file formats](https://learn.microsoft.com/power-bi/developer/projects/projects-overview)
