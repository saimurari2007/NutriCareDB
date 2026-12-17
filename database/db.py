import os
from pathlib import Path
from flask import current_app, g

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    _PSYCOPG2_AVAILABLE = True
except Exception:  # pragma: no cover - psycopg2 optional for local SQLite fallback
    psycopg2 = None
    RealDictCursor = None
    _PSYCOPG2_AVAILABLE = False

import sqlite3

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
SCHEMA_POSTGRES_PATH = Path(__file__).resolve().parent / "schema_postgres.sql"


def _use_postgres():
    """Use PostgreSQL only when DATABASE_URL is set and the driver is installed."""
    return bool(current_app.config.get("DATABASE_URL")) and _PSYCOPG2_AVAILABLE


class _PostgresConnWrapper:
    """Wrap a psycopg2 connection to mimic the sqlite3.Connection interface used by models/routes.

    - Translates sqlite3-style `?` placeholders to psycopg2-style `%s`.
    - Exposes execute/executemany/executescript/commit/rollback/close.
    """

    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=()):
        sql = sql.replace("?", "%s")
        cur = self._conn.cursor()
        cur.execute(sql, params)
        return cur

    def executemany(self, sql, params_seq):
        sql = sql.replace("?", "%s")
        cur = self._conn.cursor()
        cur.executemany(sql, params_seq)
        return cur

    def executescript(self, sql_script):
        cur = self._conn.cursor()
        cur.execute(sql_script)
        return cur

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def get_db():
    """Return a per-request database connection.

    When DATABASE_URL is configured (production / Vercel), connects to Supabase
    PostgreSQL. Otherwise falls back to a local SQLite file (dev / tests).
    """
    if "db" not in g:
        if _use_postgres():
            conn = psycopg2.connect(current_app.config["DATABASE_URL"], cursor_factory=RealDictCursor)
            g.db = _PostgresConnWrapper(conn)
            g.dialect = "postgres"
        else:
            db_path = current_app.config["DATABASE"]
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            g.db = conn
            g.dialect = "sqlite"
    return g.db


def close_db(e=None):
    """Close the per-request database connection if opened."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(seed_if_empty=True):
    """Initialize schema and optionally populate fictional demonstration records on first run."""
    db = get_db()
    dialect = g.get("dialect", "sqlite")
    schema_path = SCHEMA_POSTGRES_PATH if dialect == "postgres" else SCHEMA_PATH
    with open(schema_path, "r", encoding="utf-8") as f:
        db.executescript(f.read())
    db.commit()

    if seed_if_empty:
        from database.seed import seed_demo_data_if_empty
        seed_demo_data_if_empty(db)
