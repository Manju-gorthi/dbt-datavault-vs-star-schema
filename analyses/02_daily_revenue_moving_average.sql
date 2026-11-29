-- Daily net revenue with a 7-day moving average and a running total (window functions).
with daily as (
    select order_date, count(distinct order_id) as orders, sum(net_revenue) as revenue
    from fact_order_line
    group by order_date
)
select order_date,
       orders,
       round(revenue, 2)                                                                          as revenue,
       round(avg(revenue) over (order by order_date rows between 6 preceding and current row), 2) as revenue_7d_avg,
       round(sum(revenue) over (order by order_date), 2)                                          as cumulative_revenue
from daily
order by order_date desc
limit 10
