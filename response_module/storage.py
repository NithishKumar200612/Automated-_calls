"""Persist stock orders, appointments, issues, and new customers (SQLite + CSV)."""
import csv
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from tts_live import make_dynamic_wav

HERE = Path(__file__).parent
GREETING_DIR = HERE.parent / "greeting_module"
DEFAULT_DB = HERE / "ivr.db"
DEFAULT_STOCK_CSV = HERE / "stock_orders.csv"
DEFAULT_APPT_CSV = HERE / "appointments.csv"
DEFAULT_ISSUE_CSV = HERE / "issues.csv"
DEFAULT_USERS_CSV = GREETING_DIR / "users.csv"
DEFAULT_GREETINGS_DIR = GREETING_DIR / "greetings"


def _append_csv(csv_file, headers, row):
    csv_path = Path(csv_file)
    is_new = not csv_path.exists()
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(headers)
        writer.writerow(row)


def _insert_sqlite(db_file, create_sql, insert_sql, params):
    with closing(sqlite3.connect(Path(db_file))) as conn:
        with conn:
            conn.execute(create_sql)
            conn.execute(insert_sql, params)


def save_stock_order(
    caller_id,
    caller_name,
    stock,
    quantity,
    status="confirmed",
    db_path=None,
    csv_path=None,
):
    """Record a confirmed stock order into SQLite and stock_orders.csv."""
    ts = datetime.now().isoformat(timespec="seconds")
    _insert_sqlite(
        db_path or DEFAULT_DB,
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
        """,
        """
        INSERT INTO stock_orders (created_at, caller_id, caller_name, stock, quantity, status)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (ts, str(caller_id), str(caller_name), str(stock), int(quantity), str(status)),
    )
    _append_csv(
        csv_path or DEFAULT_STOCK_CSV,
        ["time", "caller_id", "caller_name", "stock", "quantity", "status"],
        [ts, caller_id, caller_name, stock, int(quantity), status],
    )
    return ts


def save_appointment(
    caller_id,
    caller_name,
    day,
    time_slot,
    status="confirmed",
    db_path=None,
    csv_path=None,
):
    """Record a confirmed appointment into SQLite and appointments.csv."""
    ts = datetime.now().isoformat(timespec="seconds")
    _insert_sqlite(
        db_path or DEFAULT_DB,
        """
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            caller_id TEXT NOT NULL,
            caller_name TEXT NOT NULL,
            day TEXT NOT NULL,
            time_slot TEXT NOT NULL,
            status TEXT NOT NULL
        )
        """,
        """
        INSERT INTO appointments (created_at, caller_id, caller_name, day, time_slot, status)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (ts, str(caller_id), str(caller_name), str(day), str(time_slot), str(status)),
    )
    _append_csv(
        csv_path or DEFAULT_APPT_CSV,
        ["time", "caller_id", "caller_name", "day", "time_slot", "status"],
        [ts, caller_id, caller_name, day, time_slot, status],
    )
    return ts


def save_issue(
    caller_id,
    caller_name,
    description,
    status="open",
    db_path=None,
    csv_path=None,
):
    """Record a reported issue/complaint into SQLite and issues.csv."""
    ts = datetime.now().isoformat(timespec="seconds")
    _insert_sqlite(
        db_path or DEFAULT_DB,
        """
        CREATE TABLE IF NOT EXISTS issues (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            caller_id TEXT NOT NULL,
            caller_name TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL
        )
        """,
        """
        INSERT INTO issues (created_at, caller_id, caller_name, description, status)
        VALUES (?, ?, ?, ?, ?)
        """,
        (ts, str(caller_id), str(caller_name), str(description), str(status)),
    )
    _append_csv(
        csv_path or DEFAULT_ISSUE_CSV,
        ["time", "caller_id", "caller_name", "description", "status"],
        [ts, caller_id, caller_name, description, status],
    )
    return ts


def register_customer(caller_id, name, users_csv_path=None, greetings_dir=None, generate_wav=True):
    """Add a new caller (last 10 digits) to users.csv and optionally generate Hello <name>.wav."""
    digits = re.sub(r"\D", "", str(caller_id or ""))
    phone10 = digits[-10:]
    if len(phone10) < 7 or not name:
        return None

    csv_file = Path(users_csv_path or DEFAULT_USERS_CSV)
    csv_file.parent.mkdir(parents=True, exist_ok=True)

    existing_phones = set()
    if csv_file.exists():
        with open(csv_file, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                row_digits = re.sub(r"\D", "", row.get("phone", ""))[-10:]
                if row_digits:
                    existing_phones.add(row_digits)

    if phone10 not in existing_phones:
        needs_header = not csv_file.exists() or csv_file.stat().st_size == 0
        needs_leading_newline = False
        if not needs_header:
            with open(csv_file, "rb") as fb:
                fb.seek(-1, 2)
                needs_leading_newline = fb.read(1) != b"\n"

        with open(csv_file, "a", newline="", encoding="utf-8") as f:
            if needs_leading_newline:
                f.write("\n")
            writer = csv.writer(f)
            if needs_header:
                writer.writerow(["phone", "name"])
            writer.writerow([phone10, name])

    if generate_wav:
        g_dir = Path(greetings_dir or DEFAULT_GREETINGS_DIR)
        g_dir.mkdir(parents=True, exist_ok=True)
        wav_path = g_dir / f"{phone10}.wav"
        if not wav_path.exists():
            make_dynamic_wav(f"Hello {name}", str(wav_path))

    return phone10
