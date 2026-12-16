select region, observed_at from {{ ref('stg_weather') }}
group by 1, 2 having count(*) > 1
