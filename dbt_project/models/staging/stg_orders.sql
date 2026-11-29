select
    cast(order_id as integer)                                                 as order_id,
    cast(customer_id as integer)                                              as customer_id,
    cast(order_date as date)                                                  as order_date,
    status,
    {{ hash_cols(['order_id']) }}                                             as order_hk,
    {{ hash_cols(['customer_id']) }}                                          as customer_hk,
    {{ hash_cols(['order_id', 'customer_id']) }}                              as link_order_customer_hk,
    {{ hash_cols(['order_date', 'status']) }}                                 as order_hashdiff,
    {{ load_date() }}                                                         as load_date,
    'erp.orders'                                                              as record_source
from {{ raw_file('orders') }}
