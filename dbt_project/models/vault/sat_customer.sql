-- Satellite: customer attributes with full history. A new row is inserted only when the hashdiff
-- (hash of all attributes) differs from the latest stored version of that customer.
{% if is_incremental() %}
with latest as (
    select customer_hk, customer_hashdiff
    from {{ this }}
    qualify row_number() over (partition by customer_hk order by load_date desc) = 1
)
select s.customer_hk, s.load_date, s.record_source, s.customer_hashdiff,
       s.name, s.email, s.city, s.country, s.segment
from {{ ref('stg_customers') }} s
left join latest l on l.customer_hk = s.customer_hk
where l.customer_hashdiff is null or l.customer_hashdiff <> s.customer_hashdiff
{% else %}
select customer_hk, load_date, record_source, customer_hashdiff, name, email, city, country, segment
from {{ ref('stg_customers') }}
{% endif %}
