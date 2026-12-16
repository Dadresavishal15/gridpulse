select region, observed_at, kind from {{ ref('stg_demand') }}
group by 1, 2, 3 having count(*) > 1
