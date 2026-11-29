-- Satellite: order date and status. The status changes over the life of an order (placed -> shipped -> ...),
-- every change is a new row.
{% if is_incremental() %}
with latest as (
    select order_hk, order_hashdiff
    from {{ this }}
    qualify row_number() over (partition by order_hk order by load_date desc) = 1
)
select s.order_hk, s.load_date, s.record_source, s.order_hashdiff, s.order_date, s.status
from {{ ref('stg_orders') }} s
left join latest l on l.order_hk = s.order_hk
where l.order_hashdiff is null or l.order_hashdiff <> s.order_hashdiff
{% else %}
select order_hk, load_date, record_source, order_hashdiff, order_date, status
from {{ ref('stg_orders') }}
{% endif %}
