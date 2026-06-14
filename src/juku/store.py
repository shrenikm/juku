"""
SQLite-backed persistence for Juku learning state.
"""

import datetime
import sqlite3
from pathlib import Path

from juku.enums import DomainType, MasteryStatus, Rating
from juku.exceptions import (
    ConceptNotFoundError,
    CourseNotFoundError,
    DuplicateCourseError,
)
from juku.logging_utils import get_logger
from juku.models import Concept, ConceptState, CourseMeta, ReviewSchedule
from juku.scheduler import compute_next_review

# ON DELETE CASCADE keeps state consistent when a course or concept is removed. SQLite
# applies these FK actions only to tables created with them (CREATE TABLE IF NOT EXISTS
# does not retrofit an existing DB) and only while PRAGMA foreign_keys is ON (set in
# __init__), so this governs newly created stores.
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
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    key TEXT NOT NULL,
    title TEXT NOT NULL,
    order_index INTEGER NOT NULL,
    UNIQUE (course_id, key)
);

CREATE TABLE IF NOT EXISTS concept_state (
    concept_id INTEGER PRIMARY KEY REFERENCES concepts(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    stability REAL,
    difficulty REAL,
    due TEXT,
    last_review TEXT,
    fsrs_state INTEGER,
    step INTEGER
);

CREATE TABLE IF NOT EXISTS concept_prerequisites (
    concept_id INTEGER NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    prereq_concept_id INTEGER NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    PRIMARY KEY (concept_id, prereq_concept_id)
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
        self._logger = get_logger("Store")
        self._logger.debug("opened store at %s", self._db_path)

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

    def register_course(
        self,
        meta: CourseMeta,
        concepts: list[Concept],
        prerequisites: dict[str, list[str]] | None = None,
    ) -> None:
        """
        Insert a course, its concepts, initial state, and prerequisite edges.
        """
        prerequisites = prerequisites or {}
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
            key_to_id: dict[str, int] = {}
            for concept in concepts:
                concept_cursor = self._conn.execute(
                    "INSERT INTO concepts (course_id, key, title, order_index) "
                    "VALUES (?, ?, ?, ?)",
                    (course_id, concept.key, concept.title, concept.order_index),
                )
                key_to_id[concept.key] = concept_cursor.lastrowid
                self._conn.execute(
                    "INSERT INTO concept_state "
                    "(concept_id, status, attempts, stability, difficulty, due, "
                    "last_review, fsrs_state, step) "
                    "VALUES (?, ?, 0, NULL, NULL, NULL, NULL, NULL, NULL)",
                    (concept_cursor.lastrowid, MasteryStatus.NOT_STARTED.value),
                )
            for key, prereq_keys in prerequisites.items():
                for prereq_key in prereq_keys:
                    self._conn.execute(
                        "INSERT INTO concept_prerequisites "
                        "(concept_id, prereq_concept_id) VALUES (?, ?)",
                        (key_to_id[key], key_to_id[prereq_key]),
                    )
        self._logger.info(
            "registered course '%s' with %d concepts", meta.slug, len(concepts)
        )

    def concept_states(self, course_slug: str) -> list[ConceptState]:
        """
        Return all concept states for a course, ordered by order_index.
        """
        course_id = self._course_id(course_slug)
        rows = self._conn.execute(
            "SELECT c.key, c.title, c.order_index, s.status, s.attempts, "
            "s.stability, s.difficulty, s.due, s.last_review, s.fsrs_state, "
            "s.step "
            "FROM concepts c JOIN concept_state s ON s.concept_id = c.id "
            "WHERE c.course_id = ? ORDER BY c.order_index",
            (course_id,),
        ).fetchall()
        return [self._row_to_state(course_slug, row) for row in rows]

    @staticmethod
    def _parse_dt(value: str | None) -> datetime.datetime | None:
        """
        Parse an ISO-8601 datetime string, returning None for NULL.
        """
        return datetime.datetime.fromisoformat(value) if value else None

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
                stability=row["stability"],
                difficulty=row["difficulty"],
                due=self._parse_dt(row["due"]),
                last_review=self._parse_dt(row["last_review"]),
                state=row["fsrs_state"],
                step=row["step"],
            ),
        )

    def _concept_id(self, course_slug: str, concept_key: str) -> int:
        """
        Return the internal id for a concept, raising if absent.
        """
        course_id = self._course_id(course_slug)
        row = self._conn.execute(
            "SELECT id FROM concepts WHERE course_id = ? AND key = ?",
            (course_id, concept_key),
        ).fetchone()
        if row is None:
            raise ConceptNotFoundError(f"{course_slug}:{concept_key}")
        return row["id"]

    def _state_by_concept_id(self, course_slug: str, concept_id: int) -> ConceptState:
        """
        Load a single ConceptState by internal concept id.
        """
        row = self._conn.execute(
            "SELECT c.key, c.title, c.order_index, s.status, s.attempts, "
            "s.stability, s.difficulty, s.due, s.last_review, s.fsrs_state, "
            "s.step "
            "FROM concepts c JOIN concept_state s ON s.concept_id = c.id "
            "WHERE c.id = ?",
            (concept_id,),
        ).fetchone()
        if row is None:
            raise ConceptNotFoundError(str(concept_id))
        return self._row_to_state(course_slug, row)

    def grade(
        self,
        course_slug: str,
        concept_key: str,
        rating: Rating,
        now: datetime.datetime,
    ) -> ConceptState:
        """
        Record a review outcome, update the FSRS schedule, and set mastery.
        """
        concept_id = self._concept_id(course_slug, concept_key)
        current = self._state_by_concept_id(course_slug, concept_id)
        schedule = compute_next_review(current.schedule, rating, now)
        # A failed review (AGAIN) demotes a mastered concept to LEARNING; it then
        # returns through the gate (available/next), never the due queue, and must be
        # re-earned. The FSRS card (stability/difficulty/due) is preserved across the
        # demotion so the next grade continues its history instead of resetting.
        status = (
            MasteryStatus.MASTERED if rating.is_mastered() else MasteryStatus.LEARNING
        )
        with self._conn:
            self._conn.execute(
                "UPDATE concept_state SET status = ?, attempts = attempts + 1, "
                "stability = ?, difficulty = ?, due = ?, last_review = ?, "
                "fsrs_state = ?, step = ? WHERE concept_id = ?",
                (
                    status.value,
                    schedule.stability,
                    schedule.difficulty,
                    schedule.due.isoformat() if schedule.due else None,
                    schedule.last_review.isoformat() if schedule.last_review else None,
                    schedule.state,
                    schedule.step,
                    concept_id,
                ),
            )
        self._logger.info(
            "graded %s:%s %s -> %s",
            course_slug,
            concept_key,
            rating.name.lower(),
            status.value,
        )
        return self._state_by_concept_id(course_slug, concept_id)

    def _prerequisites_map(self, course_slug: str) -> dict[str, set[str]]:
        """
        Return each concept key mapped to the set of its prerequisite keys.
        """
        course_id = self._course_id(course_slug)
        rows = self._conn.execute(
            "SELECT child.key AS ckey, parent.key AS pkey "
            "FROM concept_prerequisites cp "
            "JOIN concepts child ON child.id = cp.concept_id "
            "JOIN concepts parent ON parent.id = cp.prereq_concept_id "
            "WHERE child.course_id = ?",
            (course_id,),
        ).fetchall()
        result: dict[str, set[str]] = {}
        for row in rows:
            result.setdefault(row["ckey"], set()).add(row["pkey"])
        return result

    def available_concepts(self, course_slug: str) -> list[Concept]:
        """
        Return unmastered concepts whose prerequisites are all mastered,
        ordered by order_index.

        Includes demoted (LEARNING) concepts: a failed review re-enters a concept here
        so it is re-earned through the gate before the learner advances past it, and it
        is never surfaced via the due queue. Use concept_states to tell LEARNING
        (lapsed) from NOT_STARTED and prioritize accordingly.
        """
        states = self.concept_states(course_slug)
        mastered = {s.concept.key for s in states if s.status is MasteryStatus.MASTERED}
        prereqs = self._prerequisites_map(course_slug)
        return [
            s.concept
            for s in states
            if s.status is not MasteryStatus.MASTERED
            and prereqs.get(s.concept.key, set()) <= mastered
        ]

    def next_unmastered(self, course_slug: str) -> Concept | None:
        """
        Return the first available concept by order_index, or None.
        """
        available = self.available_concepts(course_slug)
        return available[0] if available else None

    def due_concepts(self, now: datetime.datetime) -> list[ConceptState]:
        """
        Return mastered concepts whose FSRS due time is on or before now.

        The due queue is for spaced reviews of currently-mastered concepts only.
        Demoted (LEARNING) concepts are deliberately excluded: a lapsed concept is
        re-earned through the gate (available/next), not via a focused-recall review.
        """
        rows = self._conn.execute(
            "SELECT co.slug AS course_slug, c.key, c.title, c.order_index, "
            "s.status, s.attempts, s.stability, s.difficulty, s.due, "
            "s.last_review, s.fsrs_state, s.step "
            "FROM concept_state s "
            "JOIN concepts c ON c.id = s.concept_id "
            "JOIN courses co ON co.id = c.course_id "
            "WHERE s.status = ? AND s.due IS NOT NULL AND s.due <= ? "
            "ORDER BY s.due",
            (MasteryStatus.MASTERED.value, now.isoformat()),
        ).fetchall()
        return [self._row_to_state(row["course_slug"], row) for row in rows]

    def courses(self) -> list[CourseMeta]:
        """
        Return metadata for all registered courses, ordered by slug.
        """
        rows = self._conn.execute(
            "SELECT slug, title, domain, created_at, freshness_date "
            "FROM courses ORDER BY slug"
        ).fetchall()
        return [
            CourseMeta(
                slug=row["slug"],
                title=row["title"],
                domain=DomainType(row["domain"]),
                created_at=datetime.date.fromisoformat(row["created_at"]),
                freshness_date=datetime.date.fromisoformat(row["freshness_date"]),
            )
            for row in rows
        ]

    def reset(
        self,
        course_slug: str | None = None,
        from_concept_key: str | None = None,
    ) -> None:
        """
        Clear concept state back to its initial (never-reviewed) values.

        Scope widens from a single concept-and-after, to a whole course, to the
        entire system depending on which arguments are provided.
        """
        if course_slug is None and from_concept_key is not None:
            raise ValueError("from_concept_key requires course_slug to be specified")

        reset_values = (MasteryStatus.NOT_STARTED.value,)
        base_update = (
            "UPDATE concept_state SET status = ?, attempts = 0, "
            "stability = NULL, difficulty = NULL, due = NULL, "
            "last_review = NULL, fsrs_state = NULL, step = NULL"
        )

        if course_slug is None:
            with self._conn:
                self._conn.execute(base_update, reset_values)
            self._logger.info("reset all courses")
            return

        course_id = self._course_id(course_slug)
        if from_concept_key is None:
            with self._conn:
                self._conn.execute(
                    base_update + " WHERE concept_id IN "
                    "(SELECT id FROM concepts WHERE course_id = ?)",
                    (*reset_values, course_id),
                )
            self._logger.info("reset course '%s'", course_slug)
            return

        # From-concept scope: rewind the named concept and all that follow it in
        # curriculum order (order_index is inclusive of the named concept).
        row = self._conn.execute(
            "SELECT order_index FROM concepts WHERE course_id = ? AND key = ?",
            (course_id, from_concept_key),
        ).fetchone()
        if row is None:
            raise ConceptNotFoundError(f"{course_slug}:{from_concept_key}")
        with self._conn:
            self._conn.execute(
                base_update + " WHERE concept_id IN "
                "(SELECT id FROM concepts WHERE course_id = ? AND order_index >= ?)",
                (*reset_values, course_id, row["order_index"]),
            )
        self._logger.info(
            "reset course '%s' from concept '%s'", course_slug, from_concept_key
        )
