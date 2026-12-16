-- Workload-specific smoke check on the local warehouse. Timings are host dependent.
analyze warehouse.fact_demand;
explain (analyze, buffers, timing off)
select observed_at, value_mwh
from warehouse.fact_demand
where region = 'CISO' and kind = 'demand'
  and observed_at >= '2025-12-01 00:00:00+00' and observed_at < '2026-01-01 00:00:00+00'
order by observed_at;

-- Confirm one physical row per warehouse grain after repeated loads.
select 'demand' as fact, count(*) as rows,
       count(distinct (region, observed_at, kind)) as distinct_keys
from warehouse.fact_demand
union all
select 'net_generation', count(*), count(distinct (region, observed_at))
from warehouse.fact_net_generation
union all
select 'fuel_generation', count(*), count(distinct (region, observed_at, fuel))
from warehouse.fact_generation
union all
select 'weather', count(*), count(distinct (region, observed_at))
from warehouse.fact_weather;
