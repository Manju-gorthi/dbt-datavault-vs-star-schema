-- Link: order line = relationship between an order and a product (line_no is part of the link key,
-- so the same product may appear on several lines of one order).
select link_order_line_hk, order_hk, product_hk, line_no, load_date, record_source
from (
    select *, row_number() over (partition by link_order_line_hk order by load_date) as rn
    from {{ ref('stg_order_lines') }}
) s
where rn = 1
{% if is_incremental() %}
  and link_order_line_hk not in (select link_order_line_hk from {{ this }})
{% endif %}
