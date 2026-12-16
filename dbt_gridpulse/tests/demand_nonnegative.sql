select * from {{ ref('stg_demand') }} where value_mwh < 0
