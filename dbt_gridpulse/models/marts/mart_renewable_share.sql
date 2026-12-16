with fuel_daily as (
    select region, date_utc,
           sum(value_mwh) filter (where renewable is true) as renewable_mwh,
           sum(value_mwh) filter (where renewable is false) as nonrenewable_mwh,
           sum(value_mwh) filter (where renewable is null) as unclassified_mwh,
           sum(value_mwh) filter (where renewable is not null) as classified_mwh
    from {{ ref('int_hourly_generation') }}
    group by region, date_utc
), net_daily as (
    select region, (observed_at at time zone 'UTC')::date as date_utc,
           sum(value_mwh) as net_generation_mwh
    from {{ source('warehouse', 'fact_net_generation') }}
    group by 1, 2
)
select region, date_utc, renewable_mwh, nonrenewable_mwh, unclassified_mwh, classified_mwh,
       net_generation_mwh,
       case when classified_mwh > 0 and coalesce(renewable_mwh, 0) between 0 and classified_mwh
            then 100 * coalesce(renewable_mwh, 0) / classified_mwh end as renewable_share_pct
from fuel_daily full join net_daily using (region, date_utc)
