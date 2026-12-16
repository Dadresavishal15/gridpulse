select region, observed_at from {{ ref('stg_demand') }}
where observed_at <> date_trunc('hour', observed_at, 'UTC')
