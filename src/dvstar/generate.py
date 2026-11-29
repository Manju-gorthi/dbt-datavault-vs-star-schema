"""Deterministic synthetic source-system extracts for three daily loads.

Feeds (all CSV):
  customers.csv, products.csv   full snapshot every day (typical dimension feed; attributes change over time)
  orders.csv                    delta: new orders and orders whose status changed that day
  order_lines.csv               lines of the orders that are new that day (immutable)
The generator also writes `ground_truth.json` so that tests can check the warehouse against known facts.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DATE = date(2025, 1, 1)           # business date of load day 1; day d is BASE_DATE + (d - 1) days
N_DAYS = 3
PLACES = [("Madrid", "Spain"), ("Barcelona", "Spain"), ("Lisbon", "Portugal"), ("Porto", "Portugal"), ("Milan", "Italy"),
          ("Rome", "Italy"), ("Berlin", "Germany"), ("Munich", "Germany"), ("Paris", "France"), ("Lyon", "France"),
          ("Amsterdam", "Netherlands"), ("Vienna", "Austria")]
SEGMENTS = ["consumer", "corporate", "home office"]
CATEGORIES = ["Electronics", "Furniture", "Office", "Clothing"]
NEXT_STATUS = {"placed": "shipped", "shipped": "delivered"}


def load_date(day: int) -> date:
    return BASE_DATE + timedelta(days=day - 1)


def generate(out_dir, seed: int = 7) -> dict:
    out = Path(out_dir)
    rng = np.random.default_rng(seed)
    customers: dict[int, dict] = {}
    products: dict[int, dict] = {}
    orders: dict[int, dict] = {}
    truth: dict = {"days": {}}
    next_cust, next_prod, next_order = 1, 1, 1

    def new_customer():
        nonlocal next_cust
        city, country = PLACES[rng.integers(len(PLACES))]
        c = {"customer_id": next_cust, "name": f"Customer {next_cust:04d}", "email": f"customer{next_cust:04d}@example.com",
             "city": city, "country": country, "segment": SEGMENTS[rng.integers(len(SEGMENTS))]}
        customers[next_cust] = c
        next_cust += 1
        return c["customer_id"]

    def new_product():
        nonlocal next_prod
        cat = CATEGORIES[rng.integers(len(CATEGORIES))]
        p = {"product_id": next_prod, "name": f"{cat} item {next_prod:03d}", "category": cat,
             "list_price": round(float(np.exp(rng.normal(3.5, 0.6))), 2)}
        products[next_prod] = p
        next_prod += 1
        return p["product_id"]

    def new_orders(n, dates):
        nonlocal next_order
        lines, ids = [], []
        for i in range(n):
            cid = int(rng.choice(list(customers)))
            oid = next_order
            next_order += 1
            d = dates[i]
            orders[oid] = {"order_id": oid, "customer_id": cid, "order_date": d, "status": "placed"}
            ids.append(oid)
            for ln in range(1, int(rng.integers(1, 5)) + 1):
                pid = int(rng.choice(list(products)))
                lines.append({"order_id": oid, "line_no": ln, "product_id": pid, "quantity": int(rng.integers(1, 6)),
                              "unit_price": products[pid]["list_price"]})
        return ids, lines

    for day in range(1, N_DAYS + 1):
        ld = load_date(day)
        info: dict = {"load_date": ld.isoformat()}
        if day == 1:
            for _ in range(200): new_customer()
            for _ in range(50): new_product()
            span = (ld - date(2024, 12, 1)).days
            dates = [(date(2024, 12, 1) + timedelta(days=int(rng.integers(0, span + 1)))).isoformat() for _ in range(400)]
            ids, lines = new_orders(400, dates)
            for oid in ids:                                  # older orders are further along
                age = (ld - date.fromisoformat(orders[oid]["order_date"])).days
                orders[oid]["status"] = "delivered" if age > 14 else str(rng.choice(["placed", "shipped", "delivered"]))
            changed_status = []
            info.update(new_customers=200, new_products=50, new_orders=400, changed_customers=[], changed_products=[])
        else:
            n_new_c, n_new_p = 20, 5 if day == 2 else 3
            new_c = [new_customer() for _ in range(n_new_c)]
            new_p = [new_product() for _ in range(n_new_p)]
            old = [c for c in customers if c not in new_c]
            movers = [int(x) for x in rng.choice(old, 15, replace=False)]
            for cid in movers:                               # relocation: city + country change
                options = [pl for pl in PLACES if pl[1] != customers[cid]["country"]]
                customers[cid]["city"], customers[cid]["country"] = options[rng.integers(len(options))]
            switchers = [int(x) for x in rng.choice(old, 10, replace=False)]
            for cid in switchers:
                customers[cid]["segment"] = [s for s in SEGMENTS if s != customers[cid]["segment"]][rng.integers(2)]
            old_p = [p for p in products if p not in new_p]
            repriced = [int(x) for x in rng.choice(old_p, 8 if day == 2 else 5, replace=False)]
            for pid in repriced:
                products[pid]["list_price"] = round(products[pid]["list_price"] * float(rng.uniform(0.8, 1.3)), 2)
                if products[pid]["list_price"] == 0: products[pid]["list_price"] = 0.99
            movable = [o for o, v in orders.items() if v["status"] in NEXT_STATUS]
            upd = [int(x) for x in rng.choice(movable, min(60, len(movable)), replace=False)]
            changed_status = []
            for oid in upd:
                orders[oid]["status"] = "cancelled" if rng.random() < 0.08 else NEXT_STATUS[orders[oid]["status"]]
                changed_status.append(oid)
            ids, lines = new_orders(150, [ld.isoformat()] * 150)
            info.update(new_customers=n_new_c, new_products=n_new_p, new_orders=150,
                        changed_customers=sorted(set(movers) | set(switchers)), movers=sorted(movers),
                        changed_products=sorted(repriced))
        d = out / f"day_{day}"
        d.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(customers.values()).to_csv(d / "customers.csv", index=False)
        pd.DataFrame(products.values()).to_csv(d / "products.csv", index=False)
        delta_ids = sorted(set(ids) | set(changed_status))
        pd.DataFrame([orders[o] for o in delta_ids]).to_csv(d / "orders.csv", index=False)
        pd.DataFrame(lines).to_csv(d / "order_lines.csv", index=False)
        info.update(orders_with_status_change=sorted(changed_status), order_rows_in_feed=len(delta_ids), line_rows_in_feed=len(lines),
                    customers_in_feed=len(customers), products_in_feed=len(products))
        truth["days"][str(day)] = info
    (out / "ground_truth.json").write_text(json.dumps(truth, indent=1))
    return truth


if __name__ == "__main__":
    import sys
    t = generate(sys.argv[1] if len(sys.argv) > 1 else "data/raw")
    print({d: {k: v for k, v in i.items() if not isinstance(v, list)} for d, i in t["days"].items()})
