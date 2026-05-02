"""
data/seed_database.py
---------------------
Creates and seeds the SQLite e-commerce database with realistic data.
Run this ONCE before starting the app:  python data/seed_database.py
"""

import sqlite3
import random
import os
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "ecommerce.db")

CATEGORIES = ["Electronics", "Clothing", "Books", "Home & Kitchen", "Sports", "Beauty"]

PRODUCTS = [
    ("Wireless Headphones",  "Electronics", 89.99),
    ("Bluetooth Speaker",    "Electronics", 49.99),
    ("USB-C Hub",            "Electronics", 34.99),
    ("Smart Watch",          "Electronics", 199.99),
    ("Laptop Stand",         "Electronics", 29.99),
    ("Running Shoes",        "Clothing",    79.99),
    ("Yoga Pants",           "Clothing",    39.99),
    ("Winter Jacket",        "Clothing",    129.99),
    ("Casual T-Shirt",       "Clothing",    19.99),
    ("Denim Jeans",          "Clothing",    59.99),
    ("Python Crash Course",  "Books",       29.99),
    ("Deep Learning Book",   "Books",       49.99),
    ("Fiction Novel",        "Books",       14.99),
    ("Self-Help Guide",      "Books",       18.99),
    ("Air Fryer",            "Home & Kitchen", 89.99),
    ("Coffee Maker",         "Home & Kitchen", 59.99),
    ("Blender",              "Home & Kitchen", 44.99),
    ("Yoga Mat",             "Sports",      34.99),
    ("Resistance Bands",     "Sports",      19.99),
    ("Protein Powder",       "Sports",      49.99),
    ("Face Serum",           "Beauty",      39.99),
    ("Moisturizer",          "Beauty",      24.99),
    ("Shampoo",              "Beauty",      14.99),
]

REGIONS = ["North", "South", "East", "West", "Central"]

STATUSES = ["completed", "completed", "completed", "refunded", "pending"]  # weighted


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        DROP TABLE IF EXISTS order_items;
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS customers;

        CREATE TABLE customers (
            customer_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT    NOT NULL,
            email         TEXT    UNIQUE NOT NULL,
            region        TEXT    NOT NULL,
            joined_date   TEXT    NOT NULL
        );

        CREATE TABLE products (
            product_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT    NOT NULL,
            category      TEXT    NOT NULL,
            price         REAL    NOT NULL
        );

        CREATE TABLE orders (
            order_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id   INTEGER NOT NULL REFERENCES customers(customer_id),
            order_date    TEXT    NOT NULL,
            status        TEXT    NOT NULL,
            total_amount  REAL    NOT NULL
        );

        CREATE TABLE order_items (
            item_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id      INTEGER NOT NULL REFERENCES orders(order_id),
            product_id    INTEGER NOT NULL REFERENCES products(product_id),
            quantity      INTEGER NOT NULL,
            unit_price    REAL    NOT NULL
        );
    """)


def seed_data(conn: sqlite3.Connection) -> None:
    random.seed(42)
    cur = conn.cursor()

    # --- products ---
    cur.executemany(
        "INSERT INTO products (name, category, price) VALUES (?, ?, ?)",
        PRODUCTS,
    )

    # --- customers (200 fake customers) ---
    first_names = ["Alice","Bob","Carol","David","Eve","Frank","Grace","Henry",
                   "Iris","James","Karen","Leo","Mia","Noah","Olivia","Paul",
                   "Quinn","Rachel","Sam","Tina","Uma","Victor","Wendy","Xander",
                   "Yara","Zoe"]
    last_names  = ["Smith","Johnson","Williams","Brown","Jones","Garcia","Miller",
                   "Davis","Wilson","Taylor","Anderson","Thomas","Jackson","White",
                   "Harris","Martin","Thompson","Lee","Robinson","Walker"]

    start = datetime(2023, 1, 1)
    customers = []
    for i in range(1, 201):
        fn = random.choice(first_names)
        ln = random.choice(last_names)
        email = f"{fn.lower()}.{ln.lower()}{i}@example.com"
        region = random.choice(REGIONS)
        joined = (start + timedelta(days=random.randint(0, 365))).strftime("%Y-%m-%d")
        customers.append((fn + " " + ln, email, region, joined))

    cur.executemany(
        "INSERT INTO customers (name, email, region, joined_date) VALUES (?, ?, ?, ?)",
        customers,
    )

    # --- orders + order_items (600 orders over 2023-2024) ---
    order_start = datetime(2023, 1, 1)
    order_end   = datetime(2024, 12, 31)
    delta_days  = (order_end - order_start).days

    for _ in range(600):
        cid = random.randint(1, 200)
        odate = (order_start + timedelta(days=random.randint(0, delta_days))).strftime("%Y-%m-%d")
        status = random.choice(STATUSES)

        # pick 1-4 items per order
        num_items = random.randint(1, 4)
        chosen_pids = random.sample(range(1, len(PRODUCTS) + 1), num_items)

        total = 0.0
        items = []
        for pid in chosen_pids:
            qty = random.randint(1, 3)
            price = PRODUCTS[pid - 1][2]
            total += qty * price
            items.append((pid, qty, price))

        cur.execute(
            "INSERT INTO orders (customer_id, order_date, status, total_amount) VALUES (?, ?, ?, ?)",
            (cid, odate, status, round(total, 2)),
        )
        oid = cur.lastrowid

        cur.executemany(
            "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
            [(oid, pid, qty, price) for pid, qty, price in items],
        )

    conn.commit()
    print(f"Database seeded → {DB_PATH}")
    print(f"  customers : 200")
    print(f"  products  : {len(PRODUCTS)}")
    print(f"  orders    : 600")


def main() -> None:
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)          # fresh seed every run
    conn = sqlite3.connect(DB_PATH)
    create_schema(conn)
    seed_data(conn)
    conn.close()


if __name__ == "__main__":
    main()