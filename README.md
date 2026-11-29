# Data Vault vs star schema with dbt and DuckDB

The same small retail business is modelled **twice** from the same source feeds:

1. a **Data Vault** (hubs, links, satellites) loaded **incrementally, day by day**, with hash keys and change detection, and
2. a **star schema** (Type-2 slowly changing dimensions + a fact table) built *on top of* the vault, including a **point-in-time (PIT) table**.

Everything runs locally (`dbt-duckdb`), is covered by tests, and is checked against an independent pandas calculation
and the ground truth of a synthetic data generator.

## What it demonstrates

* Incremental, **insert-only, idempotent** loading (re-running a load adds nothing).
* **Hash keys** and **hashdiffs**: a satellite stores a new row only when an attribute really changed.
* **History tracking**: customers move and change segment, products change price, orders move through statuses.
* **Point-in-time correctness**: each fact row points to the customer and product version valid *on the order date*.
* Custom **dbt tests** for data-warehouse invariants, and **negative tests** proving that they fail on corrupted data.
* Analytical SQL with CTEs and window functions (`lag`, `lead`, `rank`, moving averages, `ASOF JOIN`).

## Architecture

```mermaid
flowchart LR
    A[CSV extracts per load day] --> B[staging views<br/>typing, hash keys, hashdiffs]
    B --> C[Raw Data Vault<br/>3 hubs, 2 links, 4 satellites]
    C --> D[Star schema<br/>dim_customer, dim_product, dim_date, fact_order_line]
    C --> E[pit_customer]
    D --> F[marts and analyses]
```

```mermaid
erDiagram
    HUB_CUSTOMER ||--o{ SAT_CUSTOMER : "history of attributes"
    HUB_PRODUCT  ||--o{ SAT_PRODUCT  : "history of attributes"
    HUB_ORDER    ||--o{ SAT_ORDER    : "history of status"
    HUB_ORDER    ||--o{ LINK_ORDER_CUSTOMER : ""
    HUB_CUSTOMER ||--o{ LINK_ORDER_CUSTOMER : ""
    HUB_ORDER    ||--o{ LINK_ORDER_LINE : ""
    HUB_PRODUCT  ||--o{ LINK_ORDER_LINE : ""
    LINK_ORDER_LINE ||--|| SAT_ORDER_LINE : "quantity, unit price"
```

### Source feeds (synthetic, 3 daily loads)

| Feed | Type | Day 1 | Day 2 | Day 3 |
|---|---|---|---|---|
| customers | full snapshot | 200 | 220 (+20 new, 25 changed) | 240 (+20 new, 25 changed) |
| products | full snapshot | 50 | 55 (+5 new, 8 repriced) | 58 (+3 new, 5 repriced) |
| orders | delta (new + status changes) | 400 | 210 (150 new, 60 status changes) | 210 (150 new, 60 status changes) |
| order_lines | new orders only | 1,014 | 388 | 373 |

### How a load works

`python -m dvstar.pipeline` starts one `dbt build` per load day (a separate process each, like a scheduled job):
day 1 with `--full-refresh`, days 2 and 3 incrementally.

* **Hub** = distinct business keys; a key is inserted only if its hash is not already present.
* **Satellite** = attributes + `hashdiff`; a row is inserted only if the incoming hashdiff differs from the *latest* stored hashdiff of that key.
* **Link** = relationship between hubs, inserted once.
* **Dimensions** are rebuilt from the satellites each run: `effective_from` / `effective_to` come from `lead()` over the load dates, validity is half-open (`from <= date < to`).
* **Fact** joins `order_date` to the dimension version valid on that date. It uses `LEFT JOIN` on purpose, so a missing dimension row becomes a NULL that fails a test instead of silently disappearing.

## Results after three loads

| Layer | Table | Rows |
|---|---|---|
| Vault | hub_customer / hub_product / hub_order | 240 / 58 / 700 |
| Vault | link_order_customer / link_order_line | 700 / 1,775 |
| Vault | sat_customer / sat_product / sat_order / sat_order_line | 290 / 71 / 820 / 1,775 |
| Star | dim_customer / dim_product | 290 / 71 versions (50 + 13 are changes after the first version) |
| Star | fact_order_line | 1,775 |

Satellites grow by exactly the number of new keys plus changed keys (day 2: 20 new + 25 changed = 45 customer rows), not by the size of the feed.

**Why history tracking matters** (query `analyses/01_*.sql`): 21 customers with orders relocated to a different country. Attributing revenue to the customer's
*current* country instead of their country *when the order was placed* shifts, for example, France by -10.2% and Austria by +14.2%.
All queries and their results are in [`docs/analysis_results.md`](docs/analysis_results.md).

## Testing

`make test` (about 30 seconds) generates the data, runs the three loads in a temporary folder and checks:

* hubs contain exactly the distinct business keys found in the files (pandas reference);
* satellite increments per day equal new keys + changed keys from the generator's ground truth;
* status history is kept, and the latest status equals the last status in the files;
* **re-running a load changes nothing** (idempotence);
* fact attributes (city, country, segment, category, list price) equal an **independent pandas as-of join** for every one of the 1,775 order lines;
* total gross and net revenue reconcile with the raw files; the current dimension equals the latest snapshot;
* the PIT table points to the right satellite row for a customer who moved;
* **negative tests:** after inserting a duplicate satellite version or breaking SCD2 validity periods in a copy of the warehouse, `dbt test` must fail.

Inside dbt, every load also runs **52 tests**: uniqueness and not-null on keys, relationships between vault layers and from the fact to the dimensions,
accepted values, plus custom generic tests (`unique_combination`, `no_consecutive_duplicate_hashdiff`, `scd2_contiguous`, `one_current_row_per_key`)
and singular tests (no orphan fact rows, fact row count equals the number of order-line links).

## Vault or star? (what this project shows, not a general rule)

| | Data Vault | Star schema |
|---|---|---|
| Loading | simple, parallel, insert-only; sources added as new satellites | needs surrogate-key lookups and history logic |
| History | complete by construction (every change stored) | only if built as Type 2, and only what was loaded |
| Queries | many joins; usually not queried directly | few joins, fast and easy for analysts |
| Change in source | add a satellite, existing tables untouched | often rebuild dimensions and facts |

Here the vault is the integration and history layer, and the star is the presentation layer, both generated from the same models.
For a small, single-source warehouse the extra layer is more work than it is worth; its value appears with many sources and changing requirements.

## Repository layout

```
dbt_project/
  macros/            hash_cols, load_date, raw_file
  models/staging/    4 views (typing, hash keys, hashdiffs)
  models/vault/      3 hubs, 2 links, 4 satellites (incremental, append-only)
  models/marts/      dim_customer (SCD2), dim_product (SCD2), dim_customer_current (Type 1), dim_date,
                     order_current, fact_order_line, pit_customer, mart_revenue_by_country
  tests/             generic and singular dbt tests
analyses/            5 analytical SQL queries (CTEs, window functions)
src/dvstar/          data generator and pipeline runner
tests/               pytest end-to-end tests
docs/analysis_results.md
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
make setup
make all            # load -> analyses -> tests
```

## Limitations

* **Effective dating:** a change is dated with the load that detected it (`load_date`), not with the date it happened in the source system. The first version is valid from 1900-01-01.
* Late-arriving or out-of-order loads, deleted source rows and source corrections are not handled.
* The data is synthetic. All new orders of days 2 and 3 are dated on their load day, so those days have far more orders than the historical days (a data-generation artefact).
* MD5 hash keys are fine for a demo; production vaults often use stronger hashes and handle collisions explicitly.
* The GitHub Actions job was reproduced locally (fresh virtual environment, `pip install -r requirements.txt`, then the same `pytest` command) and passes; it has not been run on GitHub itself.

Code: MIT licence. All data in this repository is synthetic.
