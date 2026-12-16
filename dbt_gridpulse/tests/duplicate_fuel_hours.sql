select region, observed_at, fuel from {{ ref('stg_generation') }}
group by 1, 2, 3 having count(*) > 1
