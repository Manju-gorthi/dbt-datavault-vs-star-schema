select
    cast(order_id as integer)                                                 as order_id,
    cast(line_no as integer)                                                  as line_no,
    cast(product_id as integer)                                               as product_id,
    cast(quantity as integer)                                                 as quantity,
    cast(unit_price as decimal(12, 2))                                        as unit_price,
    {{ hash_cols(['order_id']) }}                                             as order_hk,
    {{ hash_cols(['product_id']) }}                                           as product_hk,
    {{ hash_cols(['order_id', 'line_no', 'product_id']) }}                    as link_order_line_hk,
    {{ hash_cols(['quantity', 'unit_price']) }}                               as line_hashdiff,
    {{ load_date() }}                                                         as load_date,
    'erp.order_lines'                                                         as record_source
from {{ raw_file('order_lines') }}
