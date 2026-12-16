select
    d.region, d.observed_at, (d.observed_at at time zone 'UTC')::date as date_utc,
    r.timezone,
    extract(hour from d.observed_at at time zone r.timezone)::integer as local_hour,
    extract(isodow from d.observed_at at time zone r.timezone)::integer as local_weekday,
    extract(month from d.observed_at at time zone r.timezone)::integer as local_month,
    d.value_mwh as demand_mwh, d.value_mwh as average_mw,
    published.value_mwh as eia_forecast_mwh
from {{ ref('stg_demand') }} d
join {{ source('warehouse', 'dim_region') }} r using (region)
left join {{ ref('stg_demand') }} published
    on d.region = published.region and d.observed_at = published.observed_at
    and published.kind = 'published_forecast'
where d.kind = 'demand'
