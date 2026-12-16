{{ config(severity='warn') }}
with sequence as (
    select region, observed_at, lag(observed_at) over (partition by region order by observed_at) as previous
    from {{ ref('int_hourly_demand') }}
)
select * from sequence where observed_at - previous > interval '1 hour'
