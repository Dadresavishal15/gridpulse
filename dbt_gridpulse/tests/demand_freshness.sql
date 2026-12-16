{{ config(severity='warn') }}
select r.region from {{ source('warehouse', 'dim_region') }} r
left join {{ ref('stg_demand') }} d on r.region = d.region and d.kind = 'demand'
group by r.region
having max(d.observed_at) is null or max(d.observed_at) < current_timestamp - interval '10 days'
