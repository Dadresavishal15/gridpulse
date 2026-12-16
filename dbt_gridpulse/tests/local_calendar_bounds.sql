select * from {{ ref('int_hourly_demand') }}
where local_hour not between 0 and 23 or local_weekday not between 1 and 7
   or local_month not between 1 and 12
