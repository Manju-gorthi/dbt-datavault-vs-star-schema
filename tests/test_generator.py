import pandas as pd

from dvstar.generate import generate


def test_generator_is_deterministic(tmp_path):
    generate(tmp_path / "a", seed=3)
    generate(tmp_path / "b", seed=3)
    for f in ("customers", "products", "orders", "order_lines"):
        pd.testing.assert_frame_equal(pd.read_csv(tmp_path / "a/day_2" / f"{f}.csv"), pd.read_csv(tmp_path / "b/day_2" / f"{f}.csv"))


def test_feeds_have_the_documented_shape(tmp_path):
    t = generate(tmp_path)["days"]
    c1, c2 = (pd.read_csv(tmp_path / f"day_{d}/customers.csv") for d in (1, 2))
    assert len(c1) == 200 and len(c2) == 220                       # full snapshots
    o2, l2 = (pd.read_csv(tmp_path / f"day_2/{f}.csv") for f in ("orders", "order_lines"))
    assert len(o2) == t["2"]["order_rows_in_feed"] and set(l2["order_id"]) <= set(o2["order_id"])   # lines only for orders in the feed
    assert t["2"]["new_orders"] == 150 and set(t["2"]["changed_customers"]).isdisjoint(range(201, 221))
