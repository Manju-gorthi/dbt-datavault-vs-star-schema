select
    cast(product_id as integer)                                               as product_id,
    name, category,
    cast(list_price as decimal(12, 2))                                        as list_price,
    {{ hash_cols(['product_id']) }}                                           as product_hk,
    {{ hash_cols(['name', 'category', 'list_price']) }}                       as product_hashdiff,
    {{ load_date() }}                                                         as load_date,
    'erp.products'                                                            as record_source
from {{ raw_file('products') }}
