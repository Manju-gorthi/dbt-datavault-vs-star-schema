-- The same revenue, attributed to a country in two ways:
--   as_of_order : country the customer lived in WHEN THE ORDER WAS PLACED (Type 2 history)
--   current     : country the customer lives in TODAY (what a Type 1 dimension would give)
-- The difference is the revenue that moves country when customers relocate.
select 'as_of_order' as method, c.country, count(distinct f.order_id) as orders, sum(f.net_revenue) as net_revenue
from {{ ref('fact_order_line') }} f
join {{ ref('dim_customer') }} c on c.customer_sk = f.customer_sk
group by c.country
union all
select 'current' as method, cc.country, count(distinct f.order_id), sum(f.net_revenue)
from {{ ref('fact_order_line') }} f
join {{ ref('dim_customer') }} c on c.customer_sk = f.customer_sk
join {{ ref('dim_customer_current') }} cc on cc.customer_hk = c.customer_hk
group by cc.country
