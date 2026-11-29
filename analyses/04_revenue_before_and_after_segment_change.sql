-- For customers whose segment changed, revenue per version of the customer record.
-- Only possible because the dimension keeps every version (Type 2) and the fact points to the right one.
with changed as (
    select customer_id from dim_customer group by customer_id having count(*) > 1
)
select c.customer_id, c.version_no, c.segment, c.effective_from, c.effective_to,
       count(distinct f.order_id) as orders,
       round(coalesce(sum(f.net_revenue), 0), 2) as revenue
from dim_customer c
join changed using (customer_id)
left join fact_order_line f using (customer_sk)
group by c.customer_id, c.version_no, c.segment, c.effective_from, c.effective_to
order by c.customer_id, c.version_no
limit 12
