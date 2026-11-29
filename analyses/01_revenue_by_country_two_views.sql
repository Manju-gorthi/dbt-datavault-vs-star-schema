-- How much revenue changes country depending on whether history is tracked (Type 2) or overwritten (Type 1)?
with pivoted as (
    select country,
           sum(case when method = 'as_of_order' then net_revenue end) as revenue_as_of_order,
           sum(case when method = 'current'     then net_revenue end) as revenue_current_address
    from mart_revenue_by_country
    group by country
)
select country,
       round(revenue_as_of_order, 2)                                   as revenue_as_of_order,
       round(revenue_current_address, 2)                               as revenue_current_address,
       round(revenue_current_address - revenue_as_of_order, 2)         as difference,
       round(100.0 * (revenue_current_address - revenue_as_of_order) / revenue_as_of_order, 1) as difference_pct
from pivoted
order by abs(revenue_current_address - revenue_as_of_order) desc
