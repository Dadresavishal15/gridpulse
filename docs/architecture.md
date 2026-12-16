# Architecture

## ETL and ELT

```mermaid
flowchart LR
    A[Request source page] --> B[Archive exact bytes]
    B --> C[Normalize schema and check units]
    C -->|Rejected| Q[Quarantine original row and reason]
    C -->|Accepted| D[Write Bronze records]
    D --> E[Commit batch and checkpoint in SQLite]
    E --> F[Spark types and reconciles revisions]
    F --> G[Silver Parquet]
    G --> H[Transactional PostgreSQL upserts]
    H --> I[dbt staging and intermediate views]
    I --> J[Gold marts and data tests]
```

Each chunk is addressed by source, dataset, region and starting UTC date. The Bronze records reference the extraction batch id and preserve the original source row as JSON. If a chunk fails after a request, any previously archived raw bodies remain available for inspection. A backfill skips completed chunks and retries the failed range. Incremental ingestion backs up a few days to pull source corrections.

The separate historical EIA balance import archives checksummed CSV files. Each Bronze value records the source file key, original timestamp, CSV line and the exact source fields it used, so the full original row is recoverable.

The local/S3 switch applies to Raw, Bronze and source quarantine. Spark stages objects to temporary local files and writes typed Parquet to the shared workspace. The PostgreSQL loader consumes those files and uses primary keys plus extraction time and batch id to prefer newer revisions.

## Warehouse relationships

```mermaid
erDiagram
    DIM_REGION ||--o{ FACT_DEMAND : identifies
    DIM_REGION ||--o{ FACT_WEATHER : represents
    DIM_REGION ||--o{ FACT_GENERATION : reports
    DIM_REGION ||--o{ FACT_NET_GENERATION : reports
    DIM_REGION ||--o{ FACT_FORECAST : predicts
    DIM_DATETIME ||--o{ FACT_DEMAND : observes
    DIM_DATETIME ||--o{ FACT_GENERATION : observes
    DIM_DATETIME ||--o{ FACT_WEATHER : observes
    DIM_DATETIME ||--o{ FACT_NET_GENERATION : observes
    DIM_DATETIME ||--o{ FACT_FORECAST : targets
    DIM_FUEL_TYPE ||--o{ FACT_GENERATION : classifies
    DIM_FORECAST_MODEL ||--o{ FACT_FORECAST : generates
    DIM_FORECAST_MODEL ||--o{ FACT_FORECAST_EVALUATION : evaluates
    DIM_REGION ||--o{ FACT_FORECAST_EVALUATION : evaluates
```

The weather/demand fact is a view of matched region-hours. The loader preserves signed net generation and validates nonnegative demand. Renewable share uses classified fuel MWh and is blank for invalid denominators.

## Airflow task order

```mermaid
flowchart LR
    A[Ingest and validate] --> B[Spark Silver] --> C[Warehouse load]
    C --> D[dbt quality gate] --> E[Train and evaluate] --> F[Refresh forecast marts]
    F --> G[Export for Power BI] --> H[Coverage] --> I[Local verification report]
```

Manual backfills and scheduled incremental runs share one DAG and one active-run slot. Each step logs locally and retries transient failures. Run manual CLI writes when the scheduled workflow is idle.

## Forecasting

```mermaid
flowchart LR
    A[Hourly regional demand] --> B[Find contiguous observations]
    B --> C[Rolling seven-day holdouts]
    C --> D[Train on earlier timestamps]
    D --> E[Compare three models on validation]
    E --> F[Select per region]
    E --> G[Report final holdout accuracy]
    F --> H[Fit from latest known hour]
    H --> I[Store seven days of targets]
```
