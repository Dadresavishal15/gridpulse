select region, date_utc, sum(demand_mwh) as consumption_mwh,
       avg(average_mw) as average_mw, max(average_mw) as peak_mw,
       min(average_mw) as minimum_mw, count(*) as observed_hours
from {{ ref('int_hourly_demand') }}
group by region, date_utc
