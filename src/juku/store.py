"""
SQLite-backed persistence for Juku learning state.
"""

import sqlite3
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    domain TEXT NOT NULL,
    created_at TEXT NOT NULL,
    freshness_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS concepts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL REFERENCES courses(id),
    key TEXT NOT NULL,
    title TEXT NOT NULL,
    order_index INTEGER NOT NULL,
    UNIQUE (course_id, key)
);

CREATE TABLE IF NOT EXISTS concept_state (
    concept_id INTEGER PRIMARY KEY REFERENCES concepts(id),
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    ease_factor REAL NOT NULL,
    interval_days INTEGER NOT NULL DEFAULT 0,
    due_date TEXT,
    last_assessed TEXT
);
"""


class Store:
    """
    Owns the SQLite connection and all reads/writes of learning state.
    """

    def __init__(self, db_path: Path) -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")

    def init_schema(self) -> None:
        """
        Create all tables if they do not already exist.
        """
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def table_names(self) -> list[str]:
        """
        Return the names of all tables in the database.
        """
        rows = self._conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        return [row["name"] for row in rows]

    def close(self) -> None:
        """
        Close the underlying connection.
        """
        self._conn.close()
