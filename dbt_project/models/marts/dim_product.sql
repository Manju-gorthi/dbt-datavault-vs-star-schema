-- Type-2 slowly changing dimension built from the vault satellite: one row per version of each product.
-- Validity is half-open: effective_from <= date < effective_to. The first version is valid from
-- 1900-01-01 (we only know a change from the load that detected it, see README "Limitations").
with versions as (
    select s.product_hk, h.product_id, s.load_date, s.name, s.category, s.list_price,
           row_number() over (partition by s.product_hk order by s.load_date) as version_no
    from {{ ref('sat_product') }} s
    join {{ ref('hub_product') }} h using (product_hk)
)
select
    md5(product_hk || '|' || cast(version_no as varchar))                           as product_sk,
    product_hk, product_id, name, category, list_price, version_no,
    case when version_no = 1 then date '1900-01-01' else load_date end            as effective_from,
    coalesce(lead(load_date) over (partition by product_hk order by load_date),
             date '9999-12-31')                                                   as effective_to,
    lead(load_date) over (partition by product_hk order by load_date) is null       as is_current
from versions
