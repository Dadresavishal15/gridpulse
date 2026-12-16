with hourly as (
    select region, date_utc, sum(demand_mwh) as energy, count(*) as hours
    from {{ ref('int_hourly_demand') }} group by 1, 2
)
select region, date_utc from hourly h full join {{ ref('mart_daily_demand') }} d using (region, date_utc)
where abs(h.energy - d.consumption_mwh) > 0.00001 or h.hours is distinct from d.observed_hours
