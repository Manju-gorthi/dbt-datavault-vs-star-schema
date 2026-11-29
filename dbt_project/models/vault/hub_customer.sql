-- Hub: one row per distinct business key, inserted once (insert-only, idempotent).
select customer_hk, customer_id, load_date, record_source
from (
    select *, row_number() over (partition by customer_hk order by load_date) as rn
    from {{ ref('stg_customers') }}
) s
where rn = 1
{% if is_incremental() %}
  and customer_hk not in (select customer_hk from {{ this }})
{% endif %}
