"""
Initialises the FININTEL AI SQLite database from schema.sql and seeds
company_master with the candidate company universe (Part 1).

Run:
    python database/db_init.py
"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import DATABASE_PATH, CANDIDATE_COMPANIES

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def init_db(seed_companies: bool = True):
    conn = get_connection()
    with open(SCHEMA_PATH, "r") as f:
        conn.executescript(f.read())

    if seed_companies:
        for c in CANDIDATE_COMPANIES:
            conn.execute(
                """INSERT OR IGNORE INTO company_master (ticker, legal_name, sector, validation_status)
                   VALUES (?, ?, ?, 'Candidate')""",
                (c["ticker"], c["name"], c["sector"]),
            )
        conn.execute(
            """INSERT INTO audit_trail (table_name, action, actor, details)
               VALUES ('company_master', 'INSERT', 'Python-Engine', 'Seeded candidate company universe')"""
        )
    conn.commit()
    conn.close()
    print(f"Database initialised at {DATABASE_PATH}")


if __name__ == "__main__":
    init_db()
