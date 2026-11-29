-- The fact table must have exactly one row per order-line link (joins must neither drop nor duplicate lines).
select *
from (
    select (select count(*) from {{ ref('fact_order_line') }}) as fact_rows,
           (select count(*) from {{ ref('link_order_line') }}) as link_rows
)
where fact_rows <> link_rows
