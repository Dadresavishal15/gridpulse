select * from {{ ref('stg_forecasts') }}
where target_at <= issue_at or target_at - issue_at > interval '168 hours'
