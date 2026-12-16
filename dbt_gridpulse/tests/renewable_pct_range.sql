select * from {{ ref('mart_renewable_share') }}
where renewable_share_pct < 0 or renewable_share_pct > 100
