"""
SQLite database connection management.

Provides a context manager for database access and handles initialization.
The database file is created automatically on first use.
"""

import os
import sqlite3
from contextlib import contextmanager

from config import settings
from db.models import ALL_TABLES


def _get_db_path() -> str:
    """Resolve the database path and ensure the parent directory exists."""
    db_path = settings.database_path
    os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)
    return db_path


def init_db():
    """Create tables if they don't exist. Safe to call multiple times."""
    with get_db() as conn:
        for table_sql in ALL_TABLES:
            conn.execute(table_sql)


@contextmanager
def get_db():
    """
    Yield a database connection with dict-like row access.

    Auto-commits on success, rolls back on error, always closes.
    """
    conn = sqlite3.connect(_get_db_path())
    conn.row_factory = sqlite3.Row  # Access columns by name
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
