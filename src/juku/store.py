"""
SQLite-backed persistence for Juku learning state.
"""

import datetime
import sqlite3
from pathlib import Path

from juku.constants import INITIAL_EASE_FACTOR
from juku.enums import MasteryStatus
from juku.exceptions import CourseNotFoundError, DuplicateCourseError
from juku.models import Concept, ConceptState, CourseMeta, ReviewSchedule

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

    def _course_id(self, slug: str) -> int:
        """
        Return the internal id for a course slug, raising if absent.
        """
        row = self._conn.execute(
            "SELECT id FROM courses WHERE slug = ?", (slug,)
        ).fetchone()
        if row is None:
            raise CourseNotFoundError(slug)
        return row["id"]

    def register_course(self, meta: CourseMeta, concepts: list[Concept]) -> None:
        """
        Insert a course, its concepts, and initial state for each concept.
        """
        existing = self._conn.execute(
            "SELECT 1 FROM courses WHERE slug = ?", (meta.slug,)
        ).fetchone()
        if existing is not None:
            raise DuplicateCourseError(meta.slug)

        with self._conn:
            cursor = self._conn.execute(
                "INSERT INTO courses (slug, title, domain, created_at, freshness_date) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    meta.slug,
                    meta.title,
                    meta.domain.value,
                    meta.created_at.isoformat(),
                    meta.freshness_date.isoformat(),
                ),
            )
            course_id = cursor.lastrowid
            for concept in concepts:
                concept_cursor = self._conn.execute(
                    "INSERT INTO concepts (course_id, key, title, order_index) "
                    "VALUES (?, ?, ?, ?)",
                    (course_id, concept.key, concept.title, concept.order_index),
                )
                self._conn.execute(
                    "INSERT INTO concept_state "
                    "(concept_id, status, attempts, repetitions, ease_factor, "
                    "interval_days, due_date, last_assessed) "
                    "VALUES (?, ?, 0, 0, ?, 0, NULL, NULL)",
                    (
                        concept_cursor.lastrowid,
                        MasteryStatus.NOT_STARTED.value,
                        INITIAL_EASE_FACTOR,
                    ),
                )

    def concept_states(self, course_slug: str) -> list[ConceptState]:
        """
        Return all concept states for a course, ordered by order_index.
        """
        course_id = self._course_id(course_slug)
        rows = self._conn.execute(
            "SELECT c.key, c.title, c.order_index, s.status, s.attempts, "
            "s.repetitions, s.ease_factor, s.interval_days, s.due_date, "
            "s.last_assessed "
            "FROM concepts c JOIN concept_state s ON s.concept_id = c.id "
            "WHERE c.course_id = ? ORDER BY c.order_index",
            (course_id,),
        ).fetchall()
        return [self._row_to_state(course_slug, row) for row in rows]

    @staticmethod
    def _parse_date(value: str | None) -> datetime.date | None:
        """
        Parse an ISO date string, returning None for NULL.
        """
        return datetime.date.fromisoformat(value) if value else None

    def _row_to_state(self, course_slug: str, row: sqlite3.Row) -> ConceptState:
        """
        Build a ConceptState from a joined concept/state row.
        """
        return ConceptState(
            concept=Concept(
                course_slug=course_slug,
                key=row["key"],
                title=row["title"],
                order_index=row["order_index"],
            ),
            status=MasteryStatus(row["status"]),
            attempts=row["attempts"],
            schedule=ReviewSchedule(
                repetitions=row["repetitions"],
                ease_factor=row["ease_factor"],
                interval_days=row["interval_days"],
                due_date=self._parse_date(row["due_date"]),
            ),
            last_assessed=self._parse_date(row["last_assessed"]),
        )

    def close(self) -> None:
        """
        Close the underlying connection.
        """
        self._conn.close()
