"""End-to-end tests: three daily loads through dbt, checked against ground truth and an independent pandas reference."""
import shutil
from datetime import date

import duckdb
import pandas as pd
import pytest

from dvstar.pipeline import run_dbt

SENTINEL = pd.Timestamp("1900-01-01")


def feed(warehouse, day, name):
    return pd.read_csv(warehouse["raw"] / f"day_{day}" / f"{name}.csv")


def versions(warehouse, name, key, cols):
    """Independent reference: version history of a snapshot feed (a new version when any attribute changes)."""
    prev, rows = {}, []
    for day in (1, 2, 3):
        for r in feed(warehouse, day, name).to_dict("records"):
            attrs = tuple(r[c] for c in cols)
            if prev.get(r[key]) != attrs:
                first = r[key] not in prev
                rows.append({key: r[key], **{c: r[c] for c in cols}, "load_date": pd.Timestamp(2025, 1, day),
                             "effective_from": SENTINEL if first else pd.Timestamp(2025, 1, day)})
                prev[r[key]] = attrs
    return pd.DataFrame(rows)


def vault_counts(con):
    tables = ["hub_customer", "hub_product", "hub_order", "link_order_customer", "link_order_line",
              "sat_customer", "sat_product", "sat_order", "sat_order_line"]
    return {t: con.execute(f"select count(*) from {t}").fetchone()[0] for t in tables}


# ------------------------------------------------------------------ vault loading
def test_hubs_hold_exactly_the_distinct_business_keys(warehouse, con):
    cust = set().union(*[set(feed(warehouse, d, "customers")["customer_id"]) for d in (1, 2, 3)])
    prod = set().union(*[set(feed(warehouse, d, "products")["product_id"]) for d in (1, 2, 3)])
    orders = set().union(*[set(feed(warehouse, d, "orders")["order_id"]) for d in (1, 2, 3)])
    assert con.execute("select count(*) from hub_customer").fetchone()[0] == len(cust)
    assert con.execute("select count(*) from hub_product").fetchone()[0] == len(prod)
    assert con.execute("select count(*) from hub_order").fetchone()[0] == len(orders)


@pytest.mark.parametrize("sat,key,new_key,changed_key", [("sat_customer", "customer", "new_customers", "changed_customers"),
                                                          ("sat_product", "product", "new_products", "changed_products")])
def test_satellites_store_only_changes(warehouse, con, sat, key, new_key, changed_key):
    rows = dict(con.execute(f"select load_date, count(*) from {sat} group by 1").fetchall())
    truth = warehouse["truth"]
    for day in (1, 2, 3):
        expected = truth[str(day)][new_key] + len(truth[str(day)][changed_key])
        assert rows[date(2025, 1, day)] == expected, f"{sat} day {day}"


def test_order_satellite_gets_one_row_per_new_or_changed_order(warehouse, con):
    rows = dict(con.execute("select load_date, count(*) from sat_order group by 1").fetchall())
    for day in (1, 2, 3):
        assert rows[date(2025, 1, day)] == warehouse["truth"][str(day)]["order_rows_in_feed"]


def test_status_history_is_kept_and_latest_status_is_correct(warehouse, con):
    changed = warehouse["truth"]["2"]["orders_with_status_change"]
    hist = con.execute("select ho.order_id, count(*) from sat_order s join hub_order ho using (order_hk) "
                       "where ho.order_id in (select unnest(?)) group by 1", [changed]).df()
    assert (hist["count_star()"] >= 2).all() and len(hist) == len(changed)
    last = pd.concat([feed(warehouse, d, "orders").assign(day=d) for d in (1, 2, 3)]).sort_values("day").groupby("order_id").last()
    got = con.execute("select order_id, current_status from order_current").df().set_index("order_id")["current_status"]
    assert (got.sort_index() == last["status"].sort_index()).all()


def test_rerunning_a_load_is_idempotent(warehouse):
    before = duckdb.connect(str(warehouse["db"]), read_only=True)
    counts_before = vault_counts(before)
    before.close()
    run_dbt("build", 3, warehouse["raw"], warehouse["db"])         # same day again, no full refresh
    after = duckdb.connect(str(warehouse["db"]), read_only=True)
    counts_after = vault_counts(after)
    after.close()
    assert counts_before == counts_after


# ------------------------------------------------------------------ star schema correctness
def test_fact_attributes_match_the_version_valid_on_the_order_date(warehouse, con):
    cust = versions(warehouse, "customers", "customer_id", ["city", "country", "segment"])
    prod = versions(warehouse, "products", "product_id", ["category", "list_price"])
    orders = pd.concat([feed(warehouse, d, "orders") for d in (1, 2, 3)]).drop_duplicates("order_id")[["order_id", "customer_id", "order_date"]]
    lines = pd.concat([feed(warehouse, d, "order_lines") for d in (1, 2, 3)])
    ref = lines.merge(orders, on="order_id")
    ref["order_date"] = pd.to_datetime(ref["order_date"])

    def asof(df, hist, key, cols):
        out = pd.merge_asof(df.sort_values("order_date"), hist.sort_values("effective_from")[[key, "effective_from"] + cols],
                            left_on="order_date", right_on="effective_from", by=key)
        return out
    ref = asof(ref, cust, "customer_id", ["city", "country", "segment"])
    ref = asof(ref, prod, "product_id", ["category", "list_price"])
    got = con.execute("""select f.order_id, f.line_no, c.city, c.country, c.segment, p.category, cast(p.list_price as double) as list_price
                         from fact_order_line f join dim_customer c using (customer_sk) join dim_product p using (product_sk)""").df()
    m = ref.merge(got, on=["order_id", "line_no"], suffixes=("_ref", "_dw"))
    assert len(m) == len(ref) == len(got)
    for col in ("city", "country", "segment", "category"):
        assert (m[f"{col}_ref"] == m[f"{col}_dw"]).all(), col
    assert ((m["list_price_ref"] - m["list_price_dw"]).abs() < 1e-9).all()


def test_some_orders_really_use_historical_attributes(con):
    """Guards against a vacuous test: customers did move, and their old orders keep the old country."""
    n = con.execute("""select count(*) from fact_order_line f join dim_customer c using (customer_sk)
                       join dim_customer_current cc using (customer_hk) where c.country <> cc.country""").fetchone()[0]
    assert n > 0


def test_revenue_reconciles_with_the_raw_files(warehouse, con):
    lines = pd.concat([feed(warehouse, d, "order_lines") for d in (1, 2, 3)])
    last = pd.concat([feed(warehouse, d, "orders").assign(day=d) for d in (1, 2, 3)]).sort_values("day").groupby("order_id").last()
    lines["amount"] = lines["quantity"] * lines["unit_price"]
    lines["status"] = lines["order_id"].map(last["status"])
    gross, net = lines["amount"].sum(), lines.loc[lines["status"] != "cancelled", "amount"].sum()
    g, n = con.execute("select sum(gross_amount), sum(net_revenue) from fact_order_line").fetchone()
    assert abs(float(g) - gross) < 0.01 and abs(float(n) - net) < 0.01
    assert gross > net            # some orders were cancelled, so the two differ


def test_current_dimension_equals_the_latest_snapshot(warehouse, con):
    latest = feed(warehouse, 3, "customers").set_index("customer_id").sort_index()
    cur = con.execute("select customer_id, city, country, segment from dim_customer_current").df().set_index("customer_id").sort_index()
    pd.testing.assert_frame_equal(cur[["city", "country", "segment"]], latest[["city", "country", "segment"]], check_dtype=False, check_index_type=False)


def test_revenue_by_country_differs_between_as_of_and_current_views(con):
    df = con.execute("select method, country, net_revenue from mart_revenue_by_country").df().pivot(index="country", columns="method", values="net_revenue")
    assert abs(float(df["as_of_order"].sum()) - float(df["current"].sum())) < 0.01    # same total ...
    assert (df["as_of_order"] - df["current"]).abs().max() > 0                        # ... different attribution


def test_pit_table_points_to_the_right_satellite_row(warehouse, con):
    mover = warehouse["truth"]["2"]["movers"][0]
    rows = con.execute("select snapshot_date, sat_customer_load_date from pit_customer p join hub_customer h using (customer_hk) "
                       "where h.customer_id = ? order by 1", [mover]).fetchall()
    assert rows == [(date(2025, 1, 1), date(2025, 1, 1)), (date(2025, 1, 2), date(2025, 1, 2)), (date(2025, 1, 3), date(2025, 1, 2))]


# ------------------------------------------------------------------ the dbt tests really catch corruption
@pytest.fixture
def broken_copy(warehouse, tmp_path):
    db = tmp_path / "wh" / "retail.duckdb"
    db.parent.mkdir()
    shutil.copy(warehouse["db"], db)
    return db


def test_dbt_test_fails_when_a_satellite_stores_a_non_change(warehouse, broken_copy):
    c = duckdb.connect(str(broken_copy))
    c.execute("insert into sat_customer select customer_hk, date '2025-01-03', record_source, customer_hashdiff, name, email, city, country, segment "
              "from sat_customer where load_date = date '2025-01-02' limit 1")
    c.close()
    with pytest.raises(RuntimeError, match="no_consecutive_duplicate_hashdiff"):
        run_dbt("test", 3, warehouse["raw"], broken_copy, select="sat_customer")


def test_dbt_test_fails_when_scd2_versions_overlap(warehouse, broken_copy):
    c = duckdb.connect(str(broken_copy))
    c.execute("update dim_customer set effective_to = date '2030-01-01' where version_no = 1 and effective_to < date '9999-01-01'")
    c.close()
    with pytest.raises(RuntimeError, match="scd2_contiguous"):
        run_dbt("test", 3, warehouse["raw"], broken_copy, select="dim_customer")
