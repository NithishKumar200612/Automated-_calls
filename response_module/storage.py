"""Persist confirmed stock orders to SQLite and a readable CSV file."""
import csv
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
DEFAULT_DB = HERE / "ivr.db"
DEFAULT_CSV = HERE / "stock_orders.csv"


def save_stock_order(
    caller_id,
    caller_name,
    stock,
    quantity,
    status="confirmed",
    db_path=None,
    csv_path=None,
):
    """Record a stock order into SQLite and append it to stock_orders.csv."""
    db_file = Path(db_path) if db_path else DEFAULT_DB
    csv_file = Path(csv_path) if csv_path else DEFAULT_CSV
    ts = datetime.now().isoformat(timespec="seconds")

    with closing(sqlite3.connect(db_file)) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS stock_orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    caller_id TEXT NOT NULL,
                    caller_name TEXT NOT NULL,
                    stock TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    status TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT INTO stock_orders (created_at, caller_id, caller_name, stock, quantity, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (ts, str(caller_id), str(caller_name), str(stock), int(quantity), str(status)),
            )

    is_new = not csv_file.exists()
    with open(csv_file, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["time", "caller_id", "caller_name", "stock", "quantity", "status"])
        writer.writerow([ts, caller_id, caller_name, stock, int(quantity), status])

    return ts
