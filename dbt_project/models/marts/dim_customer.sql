-- Type-2 slowly changing dimension built from the vault satellite: one row per version of each customer.
-- Validity is half-open: effective_from <= date < effective_to. The first version is valid from
-- 1900-01-01 (we only know a change from the load that detected it, see README "Limitations").
with versions as (
    select s.customer_hk, h.customer_id, s.load_date, s.name, s.email, s.city, s.country, s.segment,
           row_number() over (partition by s.customer_hk order by s.load_date) as version_no
    from {{ ref('sat_customer') }} s
    join {{ ref('hub_customer') }} h using (customer_hk)
)
select
    md5(customer_hk || '|' || cast(version_no as varchar))                           as customer_sk,
    customer_hk, customer_id, name, email, city, country, segment, version_no,
    case when version_no = 1 then date '1900-01-01' else load_date end            as effective_from,
    coalesce(lead(load_date) over (partition by customer_hk order by load_date),
             date '9999-12-31')                                                   as effective_to,
    lead(load_date) over (partition by customer_hk order by load_date) is null       as is_current
from versions
