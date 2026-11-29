select
    cast(customer_id as integer)                                              as customer_id,
    name, email, city, country, segment,
    {{ hash_cols(['customer_id']) }}                                          as customer_hk,
    {{ hash_cols(['name', 'email', 'city', 'country', 'segment']) }}          as customer_hashdiff,
    {{ load_date() }}                                                         as load_date,
    'crm.customers'                                                           as record_source
from {{ raw_file('customers') }}
