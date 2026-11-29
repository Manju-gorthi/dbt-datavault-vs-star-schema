-- Type-1 view of the customer dimension: only the current attributes (history overwritten).
select customer_hk, customer_id, name, email, city, country, segment from {{ ref('dim_customer') }} where is_current
