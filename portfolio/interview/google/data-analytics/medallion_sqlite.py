"""Local bronze -> silver -> gold practice with SQLite (stdlib only).

SQLite has no schemas, so layers are table prefixes: bronze_*, silver_*, gold_*.
BigQuery differences are noted inline (QUALIFY, SAFE_CAST, PARTITION BY).

Run:  python3 medallion_sqlite.py            # in-memory
      python3 medallion_sqlite.py my.db      # keep the database to explore
"""
import csv
import io
import sqlite3
import sys

RAW_CSV = """order_id,customer_id,order_date,amount
1,101,2026-11-01,120.50
2,102,2026-11-01,80
2,102,2026-11-01,80
3,101,2026-11-02,200.25
4,103,2026-11-02,not_a_number
,104,2026-11-03,50
5,102,2026-11-03,95.75
6,101,2026-11-04,60
"""


def main(db_path=":memory:"):
    con = sqlite3.connect(db_path)

    # BRONZE: raw as received, everything text, plus load metadata. No cleaning.
    con.executescript("""
        DROP TABLE IF EXISTS bronze_orders;
        CREATE TABLE bronze_orders (
            order_id TEXT, customer_id TEXT, order_date TEXT, amount TEXT,
            _ingested_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
    """)
    rows = list(csv.reader(io.StringIO(RAW_CSV)))[1:]
    con.executemany(
        "INSERT INTO bronze_orders (order_id, customer_id, order_date, amount) VALUES (?,?,?,?)",
        rows,
    )

    # SILVER: typed, deduplicated, bad rows dropped.
    # BigQuery: SAFE_CAST + QUALIFY ROW_NUMBER() = 1; here a subquery does the dedupe.
    con.executescript("""
        DROP TABLE IF EXISTS silver_orders;
        CREATE TABLE silver_orders AS
        SELECT order_id, customer_id, order_date, amount
        FROM (
            SELECT CAST(order_id AS INTEGER)    AS order_id,
                   CAST(customer_id AS INTEGER) AS customer_id,
                   order_date,
                   CAST(amount AS REAL)         AS amount,
                   ROW_NUMBER() OVER (
                       PARTITION BY order_id ORDER BY _ingested_at DESC, rowid DESC
                   ) AS rn
            FROM bronze_orders
            WHERE order_id <> ''
              -- amount must look numeric (SQLite CAST would turn text into 0 silently)
              AND amount GLOB '[0-9]*' AND amount NOT GLOB '*[^0-9.]*'
        )
        WHERE rn = 1;
    """)

    # GOLD: business-ready daily metrics, with a cumulative and day-over-day window.
    con.executescript("""
        DROP TABLE IF EXISTS gold_daily_sales;
        CREATE TABLE gold_daily_sales AS
        SELECT order_date,
               COUNT(DISTINCT order_id)    AS orders,
               COUNT(DISTINCT customer_id) AS customers,
               ROUND(SUM(amount), 2)       AS revenue
        FROM silver_orders
        GROUP BY order_date;
    """)

    for title, sql in [
        ("bronze rows", "SELECT COUNT(*) FROM bronze_orders"),
        ("silver rows (deduped, bad rows removed)", "SELECT COUNT(*) FROM silver_orders"),
        ("gold daily sales + window functions", """
            SELECT order_date, orders, customers, revenue,
                   ROUND(SUM(revenue) OVER (ORDER BY order_date), 2)            AS cumulative,
                   ROUND(revenue - LAG(revenue) OVER (ORDER BY order_date), 2)  AS vs_prev_day
            FROM gold_daily_sales ORDER BY order_date"""),
    ]:
        print(f"\n== {title}")
        for r in con.execute(sql):
            print(r)

    con.commit()
    con.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ":memory:")
