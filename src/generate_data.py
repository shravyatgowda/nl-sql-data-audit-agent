"""Build a small fictional retail SQLite DB with deliberately injected defects:
null spikes, broken foreign keys, duplicate keys, negative amounts."""
import random, sqlite3
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "retail.db"
random.seed(11)

def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    if DB.exists(): DB.unlink()
    con = sqlite3.connect(DB)
    con.executescript("""
    CREATE TABLE customers(customer_id INTEGER PRIMARY KEY, name TEXT, email TEXT, city TEXT, signup_date TEXT);
    CREATE TABLE products(product_id INTEGER PRIMARY KEY, product_name TEXT, category TEXT, unit_price REAL);
    CREATE TABLE orders(order_id INTEGER, customer_id INTEGER, product_id INTEGER, order_date TEXT,
                        quantity INTEGER, amount REAL, status TEXT,
                        FOREIGN KEY(customer_id) REFERENCES customers(customer_id),
                        FOREIGN KEY(product_id) REFERENCES products(product_id));
    """)
    cities = ["Mysuru", "Bengaluru", "Hyderabad", "Chennai", "Pune", "Delhi"]
    cust = [(i, f"Customer {i}", f"user{i}@example.com", random.choice(cities),
             (date(2023, 1, 1) + timedelta(days=random.randint(0, 900))).isoformat()) for i in range(1, 501)]
    prods = [(i, f"Product {i}", random.choice(["Grocery", "Apparel", "Electronics", "Home"]),
              round(random.uniform(50, 5000), 2)) for i in range(1, 61)]
    orders = []
    for oid in range(1, 5001):
        p = random.choice(prods); q = random.randint(1, 6)
        orders.append([oid, random.randint(1, 500), p[0],
                       (date(2025, 1, 1) + timedelta(days=random.randint(0, 364))).isoformat(),
                       q, round(p[3] * q, 2), random.choice(["delivered", "shipped", "returned", "cancelled"])])
    # ---- defects ----
    for _ in range(60): random.choice(cust)  # (customers null email below)
    cust = [list(c) for c in cust]
    for c in cust[:80]: c[2] = None                       # null email spike (16%)
    for o in orders[1000:1090]: o[1] = random.randint(900, 999)   # broken FK: no such customer
    for o in orders[2000:2035]: o[2] = 777                # broken FK: no such product
    for o in orders[3000:3060]: o[5] = None               # null amount spike
    for o in orders[3500:3520]: o[5] = -abs(o[5] or 100)  # negative amounts
    for k in range(25): orders[4000 + k][0] = orders[10 + k][0]   # duplicate order_ids
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", cust)
    con.executemany("INSERT INTO products VALUES (?,?,?,?)", prods)
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)", orders)
    con.commit()
    for t in ["customers", "products", "orders"]:
        pd.read_sql(f"SELECT * FROM {t}", con).to_csv(ROOT / "data" / "raw" / f"{t}.csv", index=False)
    print({t: con.execute(f"select count(*) from {t}").fetchone()[0] for t in ["customers", "products", "orders"]})

if __name__ == "__main__":
    main()
