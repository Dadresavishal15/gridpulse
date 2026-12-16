select * from {{ ref('mart_renewable_share') }}
where abs(classified_mwh - coalesce(renewable_mwh, 0) - coalesce(nonrenewable_mwh, 0)) > 0.00001
