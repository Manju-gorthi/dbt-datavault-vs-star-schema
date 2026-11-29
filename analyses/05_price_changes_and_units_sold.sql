-- Products whose list price changed: units sold per day while each price version was valid.
with changed as (
    select product_id from dim_product group by product_id having count(*) > 1
),
per_version as (
    select p.product_id, p.version_no, p.list_price,
           sum(f.quantity)                          as units,
           count(distinct f.order_date)             as days_with_sales
    from dim_product p
    join changed using (product_id)
    left join fact_order_line f using (product_sk)
    group by p.product_id, p.version_no, p.list_price
)
select product_id, version_no, list_price, coalesce(units, 0) as units, days_with_sales,
       round(coalesce(units, 0) * 1.0 / nullif(days_with_sales, 0), 2) as units_per_selling_day,
       round(100.0 * (list_price / lag(list_price) over (partition by product_id order by version_no) - 1), 1) as price_change_pct
from per_version
order by product_id, version_no
limit 12
