-- Satellite on the order-line link: quantity and the unit price charged at purchase time.
{% if is_incremental() %}
with latest as (
    select link_order_line_hk, line_hashdiff
    from {{ this }}
    qualify row_number() over (partition by link_order_line_hk order by load_date desc) = 1
)
select s.link_order_line_hk, s.load_date, s.record_source, s.line_hashdiff, s.quantity, s.unit_price
from {{ ref('stg_order_lines') }} s
left join latest l on l.link_order_line_hk = s.link_order_line_hk
where l.line_hashdiff is null or l.line_hashdiff <> s.line_hashdiff
{% else %}
select link_order_line_hk, load_date, record_source, line_hashdiff, quantity, unit_price
from {{ ref('stg_order_lines') }}
{% endif %}
