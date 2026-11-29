-- Latest status of every order (from the order satellite).
select o.order_hk, ho.order_id, o.order_date, o.status as current_status, o.load_date as status_since
from {{ ref('sat_order') }} o
join {{ ref('hub_order') }} ho using (order_hk)
qualify row_number() over (partition by o.order_hk order by o.load_date desc) = 1
