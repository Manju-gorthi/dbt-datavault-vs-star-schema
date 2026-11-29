-- Point-in-time (PIT) table: for every customer and every load date, which satellite row was valid.
-- Uses DuckDB's ASOF JOIN (latest satellite row with load_date <= snapshot_date).
with snapshots as (select distinct load_date as snapshot_date from {{ ref('hub_customer') }}),
base as (
    select h.customer_hk, h.customer_id, s.snapshot_date
    from {{ ref('hub_customer') }} h
    join snapshots s on s.snapshot_date >= h.load_date
)
select b.customer_hk, b.customer_id, b.snapshot_date, sc.load_date as sat_customer_load_date
from base b
asof left join {{ ref('sat_customer') }} sc
  on sc.customer_hk = b.customer_hk and b.snapshot_date >= sc.load_date
