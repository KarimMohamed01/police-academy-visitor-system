"""SQLite storage for visitor records (runs fully offline)."""
import sqlite3
from datetime import datetime

import pandas as pd

DB_PATH = "academy_visitors.db"
COLUMNS = ["id", "name", "national_id", "phone", "reason", "submitted_at"]


def _connect():
    return sqlite3.connect(DB_PATH)


def init_db():
    with _connect() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS visitors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            national_id TEXT,
            phone TEXT,
            reason TEXT,
            submitted_at TEXT
        )""")
        # Reserved for the planned staff-management feature (no UI yet).
        con.execute("""
        CREATE TABLE IF NOT EXISTS staff (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            national_id TEXT,
            phone TEXT,
            role TEXT,
            permissions TEXT
        )""")


def insert_visitor(name, national_id, phone, reason):
    # Local time (Cairo) so the admin table shows the real visit time.
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as con:
        con.execute(
            "INSERT INTO visitors (name, national_id, phone, reason, submitted_at) VALUES (?, ?, ?, ?, ?)",
            (name, national_id, phone, reason, now),
        )


def query_visitors(search=None):
    sql = f"SELECT {', '.join(COLUMNS)} FROM visitors"
    params = ()
    if search:
        like = f"%{search}%"
        sql += " WHERE name LIKE ? OR national_id LIKE ? OR phone LIKE ?"
        params = (like, like, like)
    sql += " ORDER BY submitted_at DESC"
    con = _connect()
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def export_visitors_to_excel(path):
    pd.DataFrame(query_visitors(), columns=COLUMNS).to_excel(path, index=False)
