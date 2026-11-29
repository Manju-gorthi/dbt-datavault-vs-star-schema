select
    cast(strftime(d, '%Y%m%d') as integer) as date_key,
    d                                      as date_day,
    year(d)                                as year,
    month(d)                               as month,
    isodow(d)                              as iso_day_of_week,
    isodow(d) >= 6                         as is_weekend
from (select cast(unnest(generate_series(date '2024-11-01', date '2025-03-31', interval 1 day)) as date) as d)
