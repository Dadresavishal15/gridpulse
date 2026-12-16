create schema if not exists warehouse;
set search_path to warehouse, public;

create table if not exists dim_region (
    region text primary key,
    name text not null, city text not null, timezone text not null,
    latitude double precision not null check (latitude between -90 and 90),
    longitude double precision not null check (longitude between -180 and 180)
);
create table if not exists dim_datetime (
    observed_at timestamptz primary key,
    date_utc date generated always as ((observed_at at time zone 'UTC')::date) stored,
    check (observed_at = date_trunc('hour', observed_at, 'UTC'))
);
create or replace view dim_calendar as
select day::date as date_utc
from (select min(date_utc) as first_day, max(date_utc) as last_day from dim_datetime) bounds
cross join lateral generate_series(first_day::timestamp, last_day::timestamp, interval '1 day') day;
create table if not exists dim_fuel_type (
    fuel text primary key, fuel_name text not null,
    renewable boolean
);
create table if not exists dim_forecast_model (
    model text primary key, description text not null
);
create table if not exists ingestion_batch (
    batch_id text primary key, source text not null, dataset text not null,
    region text not null references dim_region, backend text not null,
    start_date date not null, end_date date not null, extracted_at timestamptz not null,
    received integer not null, accepted integer not null, rejected integer not null,
    bronze_key text, status text not null, error text,
    check (start_date < end_date and accepted >= 0 and rejected >= 0 and received = accepted + rejected)
);
create table if not exists ingestion_watermark (
    backend text, dataset text, region text references dim_region, end_date date not null,
    primary key (backend, dataset, region)
);
create table if not exists pipeline_execution (
    run_id text primary key, step text not null,
    started_at timestamptz not null, finished_at timestamptz not null,
    status text not null check (status in ('passed', 'failed')), error text
);
create table if not exists fact_demand (
    region text references dim_region, observed_at timestamptz references dim_datetime,
    kind text check (kind in ('demand', 'published_forecast')),
    value_mwh double precision not null check (value_mwh >= 0 and value_mwh < 'Infinity'),
    batch_id text not null references ingestion_batch, extracted_at timestamptz not null,
    primary key (region, observed_at, kind)
);
create table if not exists fact_net_generation (
    region text references dim_region, observed_at timestamptz references dim_datetime,
    value_mwh double precision not null check (abs(value_mwh) < 'Infinity'),
    batch_id text not null references ingestion_batch, extracted_at timestamptz not null,
    primary key (region, observed_at)
);
create table if not exists fact_generation (
    region text references dim_region, observed_at timestamptz references dim_datetime,
    fuel text references dim_fuel_type,
    value_mwh double precision not null check (abs(value_mwh) < 'Infinity'),
    batch_id text not null references ingestion_batch, extracted_at timestamptz not null,
    primary key (region, observed_at, fuel)
);
create table if not exists fact_weather (
    region text references dim_region, observed_at timestamptz references dim_datetime,
    temperature_c double precision not null check (abs(temperature_c) < 'Infinity'),
    humidity_pct double precision not null check (humidity_pct between 0 and 100),
    precipitation_mm double precision not null check (precipitation_mm >= 0 and precipitation_mm < 'Infinity'),
    wind_kmh double precision not null check (wind_kmh >= 0 and wind_kmh < 'Infinity'),
    solar_wm2 double precision check (solar_wm2 >= 0 and solar_wm2 < 'Infinity'),
    latitude double precision not null check (latitude between -90 and 90),
    longitude double precision not null check (longitude between -180 and 180),
    batch_id text not null references ingestion_batch, extracted_at timestamptz not null,
    primary key (region, observed_at)
);
create table if not exists fact_forecast (
    region text references dim_region, model text references dim_forecast_model,
    issue_at timestamptz, target_at timestamptz references dim_datetime,
    segment text not null check (segment in ('validation', 'test', 'future')),
    prediction_mwh double precision not null check (prediction_mwh >= 0 and prediction_mwh < 'Infinity'),
    primary key (region, model, issue_at, target_at),
    check (target_at > issue_at)
);
create table if not exists fact_forecast_evaluation (
    region text references dim_region, model text references dim_forecast_model,
    issue_at timestamptz, segment text not null check (segment in ('validation', 'test')),
    samples integer not null check (samples > 0),
    mae double precision not null check (mae >= 0),
    rmse double precision not null check (rmse >= 0),
    wape_pct double precision check (wape_pct >= 0),
    mape_pct double precision check (mape_pct >= 0),
    primary key (region, model, issue_at)
);
create table if not exists forecast_selection (
    region text primary key references dim_region, model text not null references dim_forecast_model,
    selected_at timestamptz not null
);
create table if not exists fact_eia_benchmark (
    region text references dim_region,
    first_target_at timestamptz references dim_datetime,
    last_target_at timestamptz not null references dim_datetime,
    segment text not null check (segment in ('validation', 'test')),
    samples integer not null check (samples > 0),
    mae double precision not null check (mae >= 0),
    rmse double precision not null check (rmse >= 0),
    wape_pct double precision check (wape_pct >= 0),
    mape_pct double precision check (mape_pct >= 0),
    primary key (region, first_target_at, last_target_at),
    check (last_target_at >= first_target_at)
);
create index if not exists demand_time_idx on fact_demand (observed_at, kind);
create index if not exists weather_time_idx on fact_weather (observed_at);
create index if not exists fuel_time_idx on fact_generation (observed_at, fuel);
create index if not exists net_generation_time_idx on fact_net_generation (observed_at);
create index if not exists forecast_target_idx on fact_forecast (target_at, region);

create or replace view fact_weather_demand as
select
    d.region, d.observed_at, d.value_mwh as demand_mwh, w.temperature_c,
    w.humidity_pct, w.precipitation_mm, w.wind_kmh, w.solar_wm2
from fact_demand d
join fact_weather w using (region, observed_at)
where d.kind = 'demand';
