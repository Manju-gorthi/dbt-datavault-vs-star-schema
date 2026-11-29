-- Hub: one row per distinct business key, inserted once (insert-only, idempotent).
select product_hk, product_id, load_date, record_source
from (
    select *, row_number() over (partition by product_hk order by load_date) as rn
    from {{ ref('stg_products') }}
) s
where rn = 1
{% if is_incremental() %}
  and product_hk not in (select product_hk from {{ this }})
{% endif %}
