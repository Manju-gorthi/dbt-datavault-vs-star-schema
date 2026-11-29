-- Every fact row must find a customer version, a product version and a date.
select * from {{ ref('fact_order_line') }}
where customer_sk is null or product_sk is null or order_date_key is null
