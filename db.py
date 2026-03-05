import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("instalacao.sqlite3")

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    sql_path = Path(__file__).with_name("models.sql")
    with get_conn() as conn:
        conn.executescript(sql_path.read_text(encoding="utf-8"))