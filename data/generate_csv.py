"""
data/generate_csv.py
--------------------
Exports a flat CSV (sales_data.csv) from the SQLite database.
Run after seed_database.py:  python data/generate_csv.py
"""

import sqlite3
import pandas as pd
import os

DB_PATH  = os.path.join(os.path.dirname(__file__), "ecommerce.db")
CSV_PATH = os.path.join(os.path.dirname(__file__), "sales_data.csv")


def export_csv() -> None:
    conn = sqlite3.connect(DB_PATH)

    query = """
        SELECT
            o.order_id,
            o.order_date,
            strftime('%Y', o.order_date)  AS year,
            strftime('%m', o.order_date)  AS month,
            strftime('%B', o.order_date)  AS month_name,
            o.status,
            c.name       AS customer_name,
            c.region,
            p.name       AS product_name,
            p.category,
            oi.quantity,
            oi.unit_price,
            ROUND(oi.quantity * oi.unit_price, 2) AS line_total
        FROM orders o
        JOIN customers   c  ON c.customer_id = o.customer_id
        JOIN order_items oi ON oi.order_id   = o.order_id
        JOIN products    p  ON p.product_id  = oi.product_id
    """

    df = pd.read_sql_query(query, conn)
    conn.close()

    df.to_csv(CSV_PATH, index=False)
    print(f"CSV exported → {CSV_PATH}")
    print(f"  rows : {len(df):,}")
    print(f"  cols : {list(df.columns)}")


if __name__ == "__main__":
    export_csv()