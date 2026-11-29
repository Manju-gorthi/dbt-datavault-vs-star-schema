-- Satellite: product attributes (incl. list price) with full history, change-only inserts.
{% if is_incremental() %}
with latest as (
    select product_hk, product_hashdiff
    from {{ this }}
    qualify row_number() over (partition by product_hk order by load_date desc) = 1
)
select s.product_hk, s.load_date, s.record_source, s.product_hashdiff, s.name, s.category, s.list_price
from {{ ref('stg_products') }} s
left join latest l on l.product_hk = s.product_hk
where l.product_hashdiff is null or l.product_hashdiff <> s.product_hashdiff
{% else %}
select product_hk, load_date, record_source, product_hashdiff, name, category, list_price
from {{ ref('stg_products') }}
{% endif %}
