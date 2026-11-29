-- Hub: one row per distinct business key, inserted once (insert-only, idempotent).
select order_hk, order_id, load_date, record_source
from (
    select *, row_number() over (partition by order_hk order by load_date) as rn
    from {{ ref('stg_orders') }}
) s
where rn = 1
{% if is_incremental() %}
  and order_hk not in (select order_hk from {{ this }})
{% endif %}
