-- Link: which customer placed which order (insert-only).
select link_order_customer_hk, order_hk, customer_hk, load_date, record_source
from (
    select *, row_number() over (partition by link_order_customer_hk order by load_date) as rn
    from {{ ref('stg_orders') }}
) s
where rn = 1
{% if is_incremental() %}
  and link_order_customer_hk not in (select link_order_customer_hk from {{ this }})
{% endif %}
