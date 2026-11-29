-- Top 3 products by net revenue within each category (dense_rank over a partition).
with product_revenue as (
    select p.category, p.product_id, any_value(p.name) as name, sum(f.net_revenue) as revenue
    from fact_order_line f
    join dim_product p using (product_sk)
    group by p.category, p.product_id
),
ranked as (
    select *, dense_rank() over (partition by category order by revenue desc) as rank_in_category
    from product_revenue
)
select category, rank_in_category, product_id, name, round(revenue, 2) as revenue
from ranked
where rank_in_category <= 3
order by category, rank_in_category
