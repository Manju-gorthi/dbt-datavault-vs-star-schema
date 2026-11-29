-- Fact table, grain = one order line. Each line joins to the customer and product version that was
-- valid on the order date (point-in-time correct), not to the latest version.
-- LEFT joins on purpose: a missing dimension key must show up as NULL and fail the orphan test
-- instead of silently dropping the row.
select
    ll.link_order_line_hk                                         as order_line_key,
    oc.order_id,
    ll.line_no,
    dd.date_key                                                   as order_date_key,
    oc.order_date,
    c.customer_sk,
    p.product_sk,
    sl.quantity,
    sl.unit_price,
    sl.quantity * sl.unit_price                                   as gross_amount,
    oc.current_status                                             as order_status,
    oc.current_status = 'cancelled'                               as is_cancelled,
    case when oc.current_status = 'cancelled' then 0
         else sl.quantity * sl.unit_price end                     as net_revenue
from {{ ref('link_order_line') }} ll
join {{ ref('order_current') }} oc on oc.order_hk = ll.order_hk
join {{ ref('sat_order_line') }} sl on sl.link_order_line_hk = ll.link_order_line_hk
join {{ ref('link_order_customer') }} lc on lc.order_hk = ll.order_hk
left join {{ ref('dim_customer') }} c
       on c.customer_hk = lc.customer_hk and oc.order_date >= c.effective_from and oc.order_date < c.effective_to
left join {{ ref('dim_product') }} p
       on p.product_hk = ll.product_hk and oc.order_date >= p.effective_from and oc.order_date < p.effective_to
left join {{ ref('dim_date') }} dd on dd.date_day = oc.order_date
