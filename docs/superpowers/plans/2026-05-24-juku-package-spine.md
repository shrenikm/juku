# Juku Package Spine (Slice 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the deterministic bookkeeping spine of Juku — a Python package that owns the data model, SQLite persistence, SM-2 scheduling, and a CLI — with full tests. No teaching skills yet.

**Architecture:** A `juku` package separates pure domain logic (frozen `attrs` models, a pure-function SM-2 scheduler) from persistence (`store.py` over stdlib `sqlite3`) and a thin Typer CLI (`cli.py`) that wraps the store. All dynamic learning state lives in one SQLite DB at `.juku/state.db`. Content (markdown courses) is out of scope for this slice; concepts enter the DB via a JSON manifest produced later by the `learn-create` skill.

**Tech Stack:** Python 3.12, attrs (frozen models), Typer (CLI), stdlib sqlite3, pytest, Ruff. Conda env per project, deps pinned with `==` in `pyproject.toml`, managed with uv.

---

## File Structure

- `pyproject.toml` — project metadata, pinned deps, Ruff + pytest config, `juku` CLI entry point.
- `environment.yml` — conda env (`juku`) with Python + uv.
- `src/juku/__init__.py` — package marker + version.
- `src/juku/constants.py` — all constants (SM-2 defaults, default DB path).
- `src/juku/exceptions.py` — custom exception hierarchy.
- `src/juku/logging_utils.py` — `get_logger` factory.
- `src/juku/enums.py` — `DomainType`, `MasteryStatus`, `ReviewGrade`.
- `src/juku/models.py` — frozen attrs: `CourseMeta`, `Concept`, `ReviewSchedule`, `ConceptState`.
- `src/juku/scheduler.py` — pure SM-2: `compute_next_review`.
- `src/juku/store.py` — `Store` class: schema init, register, grade, queries, reset.
- `src/juku/cli.py` — Typer app wrapping `Store`.
- `tests/` — mirrors `src/juku/` with one test module per source module.

**Domain note:** This slice models only what the DB tracks — course metadata, concepts, and per-concept state (mastery + SM-2). Modules/lessons/assignments are content (markdown) handled in later slices.

---

### Task 0: Project scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `environment.yml`
- Create: `src/juku/__init__.py`
- Create: `tests/__init__.py`
- Test: `tests/test_smoke.py`

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "juku"
version = "0.1.0"
description = "Personal accelerated-learning system"
requires-python = "==3.12.*"
dependencies = [
    "attrs==24.3.0",
    "typer==0.15.1",
]

[project.optional-dependencies]
dev = [
    "pytest==8.3.4",
    "ruff==0.8.4",
]

[project.scripts]
juku = "juku.cli:app"

[tool.hatch.build.targets.wheel]
packages = ["src/juku"]

[tool.ruff]
line-length = 88
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

- [ ] **Step 2: Create `environment.yml`**

```yaml
name: juku
channels:
  - conda-forge
dependencies:
  - python=3.12
  - uv
```

- [ ] **Step 3: Create the conda env and install the package editable**

Run:
```bash
conda env create -f environment.yml
conda run -n juku uv pip install -e ".[dev]"
```
Expected: install succeeds. If any pinned version in `pyproject.toml` fails to resolve, bump it to the latest compatible release (keeping the `==` pin) and re-run.

- [ ] **Step 4: Create `src/juku/__init__.py`**

```python
"""
Juku: a personal accelerated-learning system.
"""

__version__ = "0.1.0"
```

- [ ] **Step 5: Create `tests/__init__.py`**

```python
```

- [ ] **Step 6: Write the smoke test**

`tests/test_smoke.py`:
```python
import juku


def test_package_imports_and_has_version():
    assert juku.__version__ == "0.1.0"
```

- [ ] **Step 7: Run the smoke test**

Run: `conda run -n juku pytest tests/test_smoke.py -v`
Expected: PASS

- [ ] **Step 8: Commit**

```bash
git add pyproject.toml environment.yml src/juku/__init__.py tests/__init__.py tests/test_smoke.py
git commit -m "chore: scaffold juku package with conda env and tooling"
```

---

### Task 1: Constants, exceptions, logger

**Files:**
- Create: `src/juku/constants.py`
- Create: `src/juku/exceptions.py`
- Create: `src/juku/logging_utils.py`
- Test: `tests/test_exceptions.py`

- [ ] **Step 1: Create `src/juku/constants.py`**

```python
"""
Project-wide constants for Juku.
"""

from pathlib import Path

DEFAULT_DB_PATH = Path(".juku") / "state.db"

INITIAL_EASE_FACTOR = 2.5
MIN_EASE_FACTOR = 1.3
FIRST_INTERVAL_DAYS = 1
SECOND_INTERVAL_DAYS = 6

PASS_QUALITY = 4
FAIL_QUALITY = 2
QUALITY_PASS_THRESHOLD = 3
```

- [ ] **Step 2: Create `src/juku/exceptions.py`**

```python
"""
Custom exception hierarchy for Juku.
"""


class JukuError(Exception):
    """
    Base class for all Juku errors.
    """


class CourseNotFoundError(JukuError):
    """
    Raised when a course slug is not present in the store.
    """


class ConceptNotFoundError(JukuError):
    """
    Raised when a concept key is not present for a course.
    """


class DuplicateCourseError(JukuError):
    """
    Raised when registering a course slug that already exists.
    """


class ManifestError(JukuError):
    """
    Raised when a course manifest is malformed.
    """
```

- [ ] **Step 3: Create `src/juku/logging_utils.py`**

```python
"""
Logging utilities for Juku.
"""

import logging


def get_logger(name: str) -> logging.Logger:
    """
    Return a configured logger that emits to stderr at INFO level.
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
```

- [ ] **Step 4: Write the exceptions test**

`tests/test_exceptions.py`:
```python
from juku.exceptions import (
    ConceptNotFoundError,
    CourseNotFoundError,
    DuplicateCourseError,
    JukuError,
    ManifestError,
)


def test_all_errors_inherit_from_base():
    for error_cls in (
        CourseNotFoundError,
        ConceptNotFoundError,
        DuplicateCourseError,
        ManifestError,
    ):
        assert issubclass(error_cls, JukuError)
```

- [ ] **Step 5: Run the test**

Run: `conda run -n juku pytest tests/test_exceptions.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/juku/constants.py src/juku/exceptions.py src/juku/logging_utils.py tests/test_exceptions.py
git commit -m "feat: add constants, exception hierarchy, and logger"
```

---

### Task 2: Enums

**Files:**
- Create: `src/juku/enums.py`
- Test: `tests/test_enums.py`

- [ ] **Step 1: Write the failing test**

`tests/test_enums.py`:
```python
from juku.enums import DomainType, MasteryStatus, ReviewGrade


def test_domain_type_values():
    assert DomainType.THEORY.value == "theory"
    assert DomainType.SOFTWARE.value == "software"
    assert DomainType.OTHER.value == "other"


def test_mastery_status_values():
    assert MasteryStatus.NOT_STARTED.value == "not_started"
    assert MasteryStatus.LEARNING.value == "learning"
    assert MasteryStatus.MASTERED.value == "mastered"


def test_review_grade_from_result_string():
    assert ReviewGrade.from_result("pass") is ReviewGrade.PASS
    assert ReviewGrade.from_result("fail") is ReviewGrade.FAIL
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_enums.py -v`
Expected: FAIL with "No module named 'juku.enums'"

- [ ] **Step 3: Create `src/juku/enums.py`**

```python
"""
Enumerations for Juku categorical values.
"""

from enum import Enum


class DomainType(str, Enum):
    """
    The kind of topic a course covers.
    """

    THEORY = "theory"
    SOFTWARE = "software"
    OTHER = "other"


class MasteryStatus(str, Enum):
    """
    Progress state of a concept.
    """

    NOT_STARTED = "not_started"
    LEARNING = "learning"
    MASTERED = "mastered"


class ReviewGrade(str, Enum):
    """
    Outcome of a grilling or review for a concept.
    """

    PASS = "pass"
    FAIL = "fail"

    @classmethod
    def from_result(cls, result: str) -> "ReviewGrade":
        """
        Parse a CLI-style result string into a grade.
        """
        return cls(result.strip().lower())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_enums.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/juku/enums.py tests/test_enums.py
git commit -m "feat: add DomainType, MasteryStatus, ReviewGrade enums"
```

---

### Task 3: Domain models

**Files:**
- Create: `src/juku/models.py`
- Test: `tests/test_models.py`

- [ ] **Step 1: Write the failing test**

`tests/test_models.py`:
```python
import datetime

import attrs
import pytest

from juku.enums import DomainType, MasteryStatus
from juku.models import Concept, ConceptState, CourseMeta, ReviewSchedule


def test_models_are_frozen():
    concept = Concept(
        course_slug="pytorch", key="tensors.creation", title="Creating tensors", order_index=1
    )
    with pytest.raises(attrs.exceptions.FrozenInstanceError):
        concept.title = "changed"


def test_course_meta_fields():
    meta = CourseMeta(
        slug="pytorch",
        title="PyTorch",
        domain=DomainType.SOFTWARE,
        created_at=datetime.date(2026, 5, 24),
        freshness_date=datetime.date(2026, 5, 24),
    )
    assert meta.domain is DomainType.SOFTWARE


def test_review_schedule_defaults_for_new_concept():
    schedule = ReviewSchedule.initial()
    assert schedule.repetitions == 0
    assert schedule.ease_factor == 2.5
    assert schedule.interval_days == 0
    assert schedule.due_date is None


def test_concept_state_holds_status_and_schedule():
    state = ConceptState(
        concept=Concept(
            course_slug="pytorch",
            key="tensors.creation",
            title="Creating tensors",
            order_index=1,
        ),
        status=MasteryStatus.NOT_STARTED,
        attempts=0,
        schedule=ReviewSchedule.initial(),
        last_assessed=None,
    )
    assert state.status is MasteryStatus.NOT_STARTED
    assert state.schedule.repetitions == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_models.py -v`
Expected: FAIL with "No module named 'juku.models'"

- [ ] **Step 3: Create `src/juku/models.py`**

```python
"""
Frozen domain models for Juku state.
"""

import datetime
from typing import Optional

import attrs

from juku.constants import INITIAL_EASE_FACTOR
from juku.enums import DomainType, MasteryStatus


@attrs.frozen
class CourseMeta:
    """
    Metadata describing a registered course.
    """

    slug: str
    title: str
    domain: DomainType
    created_at: datetime.date
    freshness_date: datetime.date


@attrs.frozen
class Concept:
    """
    A single masterable, reviewable unit within a course.
    """

    course_slug: str
    key: str
    title: str
    order_index: int


@attrs.frozen
class ReviewSchedule:
    """
    SM-2 scheduling state for a concept.
    """

    repetitions: int
    ease_factor: float
    interval_days: int
    due_date: Optional[datetime.date]

    @classmethod
    def initial(cls) -> "ReviewSchedule":
        """
        Return the schedule for a concept that has never been reviewed.
        """
        return cls(
            repetitions=0,
            ease_factor=INITIAL_EASE_FACTOR,
            interval_days=0,
            due_date=None,
        )


@attrs.frozen
class ConceptState:
    """
    The full dynamic state of a concept: mastery plus review schedule.
    """

    concept: Concept
    status: MasteryStatus
    attempts: int
    schedule: ReviewSchedule
    last_assessed: Optional[datetime.date]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/juku/models.py tests/test_models.py
git commit -m "feat: add frozen domain models"
```

---

### Task 4: SM-2 scheduler (pure functions)

**Files:**
- Create: `src/juku/scheduler.py`
- Test: `tests/test_scheduler.py`

This is the deterministic heart of the system. The scheduler is pure: it takes the current schedule, a grade, and today's date, and returns a new schedule. `today` is always injected for deterministic tests.

Quality mapping: PASS -> 4, FAIL -> 2 (below the pass threshold of 3). EF is updated every review per classic SM-2; `interval_days` uses the pre-update EF for the third-and-later repetition.

- [ ] **Step 1: Write the failing tests**

`tests/test_scheduler.py`:
```python
import datetime

from juku.enums import ReviewGrade
from juku.models import ReviewSchedule
from juku.scheduler import compute_next_review

TODAY = datetime.date(2026, 5, 24)


def test_first_pass_sets_interval_one_day():
    result = compute_next_review(ReviewSchedule.initial(), ReviewGrade.PASS, TODAY)
    assert result.repetitions == 1
    assert result.interval_days == 1
    assert result.due_date == datetime.date(2026, 5, 25)
    # Quality 4 leaves the ease factor unchanged.
    assert result.ease_factor == 2.5


def test_second_pass_sets_interval_six_days():
    after_first = compute_next_review(ReviewSchedule.initial(), ReviewGrade.PASS, TODAY)
    after_second = compute_next_review(after_first, ReviewGrade.PASS, TODAY)
    assert after_second.repetitions == 2
    assert after_second.interval_days == 6
    assert after_second.due_date == datetime.date(2026, 5, 30)


def test_third_pass_multiplies_interval_by_ease_factor():
    schedule = ReviewSchedule.initial()
    for _ in range(3):
        schedule = compute_next_review(schedule, ReviewGrade.PASS, TODAY)
    # Third pass: interval = round(6 * 2.5) = 15.
    assert schedule.repetitions == 3
    assert schedule.interval_days == 15
    assert schedule.due_date == datetime.date(2026, 6, 8)


def test_fail_resets_repetitions_and_lowers_ease_factor():
    schedule = ReviewSchedule.initial()
    for _ in range(3):
        schedule = compute_next_review(schedule, ReviewGrade.PASS, TODAY)
    failed = compute_next_review(schedule, ReviewGrade.FAIL, TODAY)
    assert failed.repetitions == 0
    assert failed.interval_days == 1
    assert failed.due_date == datetime.date(2026, 5, 25)
    # Quality 2 lowers EF by 0.32.
    assert abs(failed.ease_factor - (2.5 - 0.32)) < 1e-9


def test_ease_factor_never_drops_below_minimum():
    schedule = ReviewSchedule.initial()
    for _ in range(20):
        schedule = compute_next_review(schedule, ReviewGrade.FAIL, TODAY)
    assert schedule.ease_factor >= 1.3
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `conda run -n juku pytest tests/test_scheduler.py -v`
Expected: FAIL with "No module named 'juku.scheduler'"

- [ ] **Step 3: Create `src/juku/scheduler.py`**

```python
"""
SM-2 spaced-repetition scheduling, implemented as pure functions.
"""

import datetime

from juku.constants import (
    FAIL_QUALITY,
    FIRST_INTERVAL_DAYS,
    MIN_EASE_FACTOR,
    PASS_QUALITY,
    QUALITY_PASS_THRESHOLD,
    SECOND_INTERVAL_DAYS,
)
from juku.enums import ReviewGrade
from juku.models import ReviewSchedule


def _updated_ease_factor(ease_factor: float, quality: int) -> float:
    """
    Apply the SM-2 ease-factor update, clamped at the minimum.
    """
    delta = 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
    return max(MIN_EASE_FACTOR, ease_factor + delta)


def compute_next_review(
    current: ReviewSchedule, grade: ReviewGrade, today: datetime.date
) -> ReviewSchedule:
    """
    Return the schedule after grading a concept on the given day.
    """
    quality = PASS_QUALITY if grade is ReviewGrade.PASS else FAIL_QUALITY
    ease_factor = _updated_ease_factor(current.ease_factor, quality)

    if quality < QUALITY_PASS_THRESHOLD:
        repetitions = 0
        interval_days = FIRST_INTERVAL_DAYS
    else:
        if current.repetitions == 0:
            interval_days = FIRST_INTERVAL_DAYS
        elif current.repetitions == 1:
            interval_days = SECOND_INTERVAL_DAYS
        else:
            interval_days = round(current.interval_days * current.ease_factor)
        repetitions = current.repetitions + 1

    due_date = today + datetime.timedelta(days=interval_days)
    return ReviewSchedule(
        repetitions=repetitions,
        ease_factor=ease_factor,
        interval_days=interval_days,
        due_date=due_date,
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `conda run -n juku pytest tests/test_scheduler.py -v`
Expected: PASS (all 5)

- [ ] **Step 5: Commit**

```bash
git add src/juku/scheduler.py tests/test_scheduler.py
git commit -m "feat: add pure SM-2 scheduler"
```

---

### Task 5: Store — schema initialization

**Files:**
- Create: `src/juku/store.py`
- Test: `tests/test_store_init.py`

The `Store` wraps a SQLite connection. The schema has three tables: `courses`, `concepts`, and `concept_state` (one row per concept, holding mastery + SM-2 fields). Dates are stored as ISO strings.

- [ ] **Step 1: Write the failing test**

`tests/test_store_init.py`:
```python
from juku.store import Store


def test_init_creates_tables(tmp_path):
    db_path = tmp_path / "state.db"
    store = Store(db_path)
    store.init_schema()
    names = store.table_names()
    assert {"courses", "concepts", "concept_state"} <= set(names)
    store.close()


def test_init_schema_is_idempotent(tmp_path):
    db_path = tmp_path / "state.db"
    store = Store(db_path)
    store.init_schema()
    store.init_schema()
    assert {"courses", "concepts", "concept_state"} <= set(store.table_names())
    store.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_store_init.py -v`
Expected: FAIL with "No module named 'juku.store'"

- [ ] **Step 3: Create `src/juku/store.py`**

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_store_init.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/juku/store.py tests/test_store_init.py
git commit -m "feat: add Store with schema initialization"
```

---

### Task 6: Store — register course and read concepts

**Files:**
- Modify: `src/juku/store.py`
- Test: `tests/test_store_register.py`

Registering a course inserts the course row, all concept rows, and a `concept_state` row per concept initialized to `not_started` with `ReviewSchedule.initial()` values.

- [ ] **Step 1: Write the failing test**

`tests/test_store_register.py`:
```python
import datetime

import pytest

from juku.enums import DomainType, MasteryStatus
from juku.exceptions import CourseNotFoundError, DuplicateCourseError
from juku.models import Concept, CourseMeta
from juku.store import Store

META = CourseMeta(
    slug="pytorch",
    title="PyTorch",
    domain=DomainType.SOFTWARE,
    created_at=datetime.date(2026, 5, 24),
    freshness_date=datetime.date(2026, 5, 24),
)
CONCEPTS = [
    Concept(course_slug="pytorch", key="tensors.creation", title="Creating tensors", order_index=1),
    Concept(course_slug="pytorch", key="tensors.broadcasting", title="Broadcasting", order_index=2),
]


def _store(tmp_path):
    store = Store(tmp_path / "state.db")
    store.init_schema()
    return store


def test_register_then_read_states(tmp_path):
    store = _store(tmp_path)
    store.register_course(META, CONCEPTS)
    states = store.concept_states("pytorch")
    assert [s.concept.key for s in states] == ["tensors.creation", "tensors.broadcasting"]
    assert all(s.status is MasteryStatus.NOT_STARTED for s in states)
    assert states[0].schedule.ease_factor == 2.5
    store.close()


def test_register_duplicate_course_raises(tmp_path):
    store = _store(tmp_path)
    store.register_course(META, CONCEPTS)
    with pytest.raises(DuplicateCourseError):
        store.register_course(META, CONCEPTS)
    store.close()


def test_concept_states_unknown_course_raises(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(CourseNotFoundError):
        store.concept_states("nope")
    store.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_store_register.py -v`
Expected: FAIL with "AttributeError: 'Store' object has no attribute 'register_course'"

- [ ] **Step 3: Add registration and read methods to `src/juku/store.py`**

Add these imports at the top (merge with existing import lines):
```python
import datetime

from juku.constants import INITIAL_EASE_FACTOR
from juku.enums import DomainType, MasteryStatus
from juku.exceptions import CourseNotFoundError, DuplicateCourseError
from juku.models import Concept, ConceptState, CourseMeta, ReviewSchedule
```

Add these methods to the `Store` class:
```python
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
        self, meta: CourseMeta, concepts: list[Concept]
    ) -> None:
        """
        Insert a course, its concepts, and initial state for each concept.
        """
        existing = self._conn.execute(
            "SELECT 1 FROM courses WHERE slug = ?", (meta.slug,)
        ).fetchone()
        if existing is not None:
            raise DuplicateCourseError(meta.slug)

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
        self._conn.commit()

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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_store_register.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/juku/store.py tests/test_store_register.py
git commit -m "feat: add course registration and concept-state reads to Store"
```

---

### Task 7: Store — grade a concept

**Files:**
- Modify: `src/juku/store.py`
- Test: `tests/test_store_grade.py`

Grading a concept: increment attempts, set `last_assessed` to `today`. On PASS, set status to `mastered` and advance the SM-2 schedule via `compute_next_review`. On FAIL, set status to `learning` and also run `compute_next_review` (which resets the schedule). Returns the updated `ConceptState`.

- [ ] **Step 1: Write the failing test**

`tests/test_store_grade.py`:
```python
import datetime

import pytest

from juku.enums import DomainType, MasteryStatus, ReviewGrade
from juku.exceptions import ConceptNotFoundError
from juku.models import Concept, CourseMeta
from juku.store import Store

TODAY = datetime.date(2026, 5, 24)
META = CourseMeta(
    slug="pytorch",
    title="PyTorch",
    domain=DomainType.SOFTWARE,
    created_at=TODAY,
    freshness_date=TODAY,
)
CONCEPTS = [
    Concept(course_slug="pytorch", key="tensors.creation", title="Creating tensors", order_index=1),
]


def _store(tmp_path):
    store = Store(tmp_path / "state.db")
    store.init_schema()
    store.register_course(META, CONCEPTS)
    return store


def test_pass_marks_mastered_and_schedules(tmp_path):
    store = _store(tmp_path)
    state = store.grade("pytorch", "tensors.creation", ReviewGrade.PASS, TODAY)
    assert state.status is MasteryStatus.MASTERED
    assert state.attempts == 1
    assert state.last_assessed == TODAY
    assert state.schedule.repetitions == 1
    assert state.schedule.due_date == datetime.date(2026, 5, 25)
    store.close()


def test_fail_marks_learning_and_increments_attempts(tmp_path):
    store = _store(tmp_path)
    store.grade("pytorch", "tensors.creation", ReviewGrade.FAIL, TODAY)
    state = store.grade("pytorch", "tensors.creation", ReviewGrade.FAIL, TODAY)
    assert state.status is MasteryStatus.LEARNING
    assert state.attempts == 2
    assert state.schedule.repetitions == 0
    store.close()


def test_grade_persists_across_reads(tmp_path):
    store = _store(tmp_path)
    store.grade("pytorch", "tensors.creation", ReviewGrade.PASS, TODAY)
    reloaded = store.concept_states("pytorch")[0]
    assert reloaded.status is MasteryStatus.MASTERED
    store.close()


def test_grade_unknown_concept_raises(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(ConceptNotFoundError):
        store.grade("pytorch", "does.not.exist", ReviewGrade.PASS, TODAY)
    store.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_store_grade.py -v`
Expected: FAIL with "AttributeError: 'Store' object has no attribute 'grade'"

- [ ] **Step 3: Add grading to `src/juku/store.py`**

Add to the imports block:
```python
from juku.enums import ReviewGrade
from juku.scheduler import compute_next_review
```

Add these methods to the `Store` class:
```python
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
            "s.repetitions, s.ease_factor, s.interval_days, s.due_date, "
            "s.last_assessed "
            "FROM concepts c JOIN concept_state s ON s.concept_id = c.id "
            "WHERE c.id = ?",
            (concept_id,),
        ).fetchone()
        return self._row_to_state(course_slug, row)

    def grade(
        self,
        course_slug: str,
        concept_key: str,
        grade: ReviewGrade,
        today: datetime.date,
    ) -> ConceptState:
        """
        Record a grading outcome and update mastery and the SM-2 schedule.
        """
        concept_id = self._concept_id(course_slug, concept_key)
        current = self._state_by_concept_id(course_slug, concept_id)
        new_schedule = compute_next_review(current.schedule, grade, today)
        status = (
            MasteryStatus.MASTERED
            if grade is ReviewGrade.PASS
            else MasteryStatus.LEARNING
        )
        self._conn.execute(
            "UPDATE concept_state SET status = ?, attempts = attempts + 1, "
            "repetitions = ?, ease_factor = ?, interval_days = ?, due_date = ?, "
            "last_assessed = ? WHERE concept_id = ?",
            (
                status.value,
                new_schedule.repetitions,
                new_schedule.ease_factor,
                new_schedule.interval_days,
                new_schedule.due_date.isoformat() if new_schedule.due_date else None,
                today.isoformat(),
                concept_id,
            ),
        )
        self._conn.commit()
        return self._state_by_concept_id(course_slug, concept_id)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_store_grade.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/juku/store.py tests/test_store_grade.py
git commit -m "feat: add concept grading with SM-2 update to Store"
```

---

### Task 8: Store — due, next-unmastered, and status queries

**Files:**
- Modify: `src/juku/store.py`
- Test: `tests/test_store_queries.py`

`due_concepts(today)` returns mastered concepts across all courses whose `due_date <= today`, ordered by due date. `next_unmastered(course)` returns the lowest-order concept not yet mastered (the hard gate), or `None`. `courses()` lists registered course metadata.

- [ ] **Step 1: Write the failing test**

`tests/test_store_queries.py`:
```python
import datetime

from juku.enums import DomainType, ReviewGrade
from juku.models import Concept, CourseMeta
from juku.store import Store

TODAY = datetime.date(2026, 5, 24)


def _meta(slug):
    return CourseMeta(
        slug=slug,
        title=slug.title(),
        domain=DomainType.SOFTWARE,
        created_at=TODAY,
        freshness_date=TODAY,
    )


def _concepts(slug):
    return [
        Concept(course_slug=slug, key="a", title="A", order_index=1),
        Concept(course_slug=slug, key="b", title="B", order_index=2),
    ]


def _store(tmp_path):
    store = Store(tmp_path / "state.db")
    store.init_schema()
    return store


def test_next_unmastered_respects_order(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    assert store.next_unmastered("pytorch").key == "a"
    store.grade("pytorch", "a", ReviewGrade.PASS, TODAY)
    assert store.next_unmastered("pytorch").key == "b"
    store.close()


def test_next_unmastered_returns_none_when_all_mastered(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    store.grade("pytorch", "a", ReviewGrade.PASS, TODAY)
    store.grade("pytorch", "b", ReviewGrade.PASS, TODAY)
    assert store.next_unmastered("pytorch") is None
    store.close()


def test_due_concepts_across_courses(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    store.register_course(_meta("math"), _concepts("math"))
    # Master one concept in each; both become due the next day.
    store.grade("pytorch", "a", ReviewGrade.PASS, TODAY)
    store.grade("math", "a", ReviewGrade.PASS, TODAY)
    due_today = store.due_concepts(TODAY)
    assert due_today == []
    due_tomorrow = store.due_concepts(datetime.date(2026, 5, 25))
    due_keys = {(s.concept.course_slug, s.concept.key) for s in due_tomorrow}
    assert due_keys == {("pytorch", "a"), ("math", "a")}
    store.close()


def test_courses_lists_registered_metadata(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    slugs = [c.slug for c in store.courses()]
    assert slugs == ["pytorch"]
    store.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_store_queries.py -v`
Expected: FAIL with "AttributeError: 'Store' object has no attribute 'next_unmastered'"

- [ ] **Step 3: Add query methods to `src/juku/store.py`**

Add these methods to the `Store` class:
```python
    def next_unmastered(self, course_slug: str) -> Concept | None:
        """
        Return the lowest-order concept not yet mastered, or None.
        """
        for state in self.concept_states(course_slug):
            if state.status is not MasteryStatus.MASTERED:
                return state.concept
        return None

    def due_concepts(self, today: datetime.date) -> list[ConceptState]:
        """
        Return mastered concepts due for review on or before today.
        """
        rows = self._conn.execute(
            "SELECT co.slug AS course_slug, c.key, c.title, c.order_index, "
            "s.status, s.attempts, s.repetitions, s.ease_factor, "
            "s.interval_days, s.due_date, s.last_assessed "
            "FROM concept_state s "
            "JOIN concepts c ON c.id = s.concept_id "
            "JOIN courses co ON co.id = c.course_id "
            "WHERE s.status = ? AND s.due_date IS NOT NULL AND s.due_date <= ? "
            "ORDER BY s.due_date",
            (MasteryStatus.MASTERED.value, today.isoformat()),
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_store_queries.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/juku/store.py tests/test_store_queries.py
git commit -m "feat: add due, next-unmastered, and course-listing queries"
```

---

### Task 9: Store — reset / rewind

**Files:**
- Modify: `src/juku/store.py`
- Test: `tests/test_store_reset.py`

Reset clears state back to `not_started` with `ReviewSchedule.initial()` values. Three scopes: whole system (no args), one course (`course_slug`), or from a concept forward (`course_slug` + `from_concept_key`, clearing every concept with `order_index >= that concept`). Concept/course rows are preserved; only `concept_state` is reset.

- [ ] **Step 1: Write the failing test**

`tests/test_store_reset.py`:
```python
import datetime

import pytest

from juku.enums import DomainType, MasteryStatus, ReviewGrade
from juku.exceptions import ConceptNotFoundError
from juku.models import Concept, CourseMeta
from juku.store import Store

TODAY = datetime.date(2026, 5, 24)


def _meta(slug):
    return CourseMeta(
        slug=slug,
        title=slug.title(),
        domain=DomainType.SOFTWARE,
        created_at=TODAY,
        freshness_date=TODAY,
    )


def _concepts(slug):
    return [
        Concept(course_slug=slug, key="a", title="A", order_index=1),
        Concept(course_slug=slug, key="b", title="B", order_index=2),
        Concept(course_slug=slug, key="c", title="C", order_index=3),
    ]


def _store(tmp_path):
    store = Store(tmp_path / "state.db")
    store.init_schema()
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    store.register_course(_meta("math"), _concepts("math"))
    for key in ("a", "b", "c"):
        store.grade("pytorch", key, ReviewGrade.PASS, TODAY)
        store.grade("math", key, ReviewGrade.PASS, TODAY)
    return store


def _statuses(store, slug):
    return {s.concept.key: s.status for s in store.concept_states(slug)}


def test_reset_whole_system(tmp_path):
    store = _store(tmp_path)
    store.reset()
    assert all(v is MasteryStatus.NOT_STARTED for v in _statuses(store, "pytorch").values())
    assert all(v is MasteryStatus.NOT_STARTED for v in _statuses(store, "math").values())
    store.close()


def test_reset_single_course_leaves_others(tmp_path):
    store = _store(tmp_path)
    store.reset(course_slug="pytorch")
    assert all(v is MasteryStatus.NOT_STARTED for v in _statuses(store, "pytorch").values())
    assert all(v is MasteryStatus.MASTERED for v in _statuses(store, "math").values())
    store.close()


def test_reset_from_concept_clears_that_and_later(tmp_path):
    store = _store(tmp_path)
    store.reset(course_slug="pytorch", from_concept_key="b")
    statuses = _statuses(store, "pytorch")
    assert statuses["a"] is MasteryStatus.MASTERED
    assert statuses["b"] is MasteryStatus.NOT_STARTED
    assert statuses["c"] is MasteryStatus.NOT_STARTED
    store.close()


def test_reset_from_unknown_concept_raises(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(ConceptNotFoundError):
        store.reset(course_slug="pytorch", from_concept_key="zzz")
    store.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_store_reset.py -v`
Expected: FAIL with "AttributeError: 'Store' object has no attribute 'reset'"

- [ ] **Step 3: Add reset to `src/juku/store.py`**

Add this method to the `Store` class:
```python
    def reset(
        self,
        course_slug: str | None = None,
        from_concept_key: str | None = None,
    ) -> None:
        """
        Clear concept state back to its initial values.

        Scope widens from a single concept-and-after, to a whole course, to the
        entire system depending on which arguments are provided.
        """
        reset_values = (
            MasteryStatus.NOT_STARTED.value,
            INITIAL_EASE_FACTOR,
        )
        base_update = (
            "UPDATE concept_state SET status = ?, attempts = 0, repetitions = 0, "
            "ease_factor = ?, interval_days = 0, due_date = NULL, "
            "last_assessed = NULL"
        )

        if course_slug is None:
            self._conn.execute(base_update, reset_values)
            self._conn.commit()
            return

        course_id = self._course_id(course_slug)
        if from_concept_key is None:
            self._conn.execute(
                base_update + " WHERE concept_id IN "
                "(SELECT id FROM concepts WHERE course_id = ?)",
                (*reset_values, course_id),
            )
            self._conn.commit()
            return

        from_concept_id = self._concept_id(course_slug, from_concept_key)
        order_row = self._conn.execute(
            "SELECT order_index FROM concepts WHERE id = ?", (from_concept_id,)
        ).fetchone()
        self._conn.execute(
            base_update + " WHERE concept_id IN "
            "(SELECT id FROM concepts WHERE course_id = ? AND order_index >= ?)",
            (*reset_values, course_id, order_row["order_index"]),
        )
        self._conn.commit()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_store_reset.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/juku/store.py tests/test_store_reset.py
git commit -m "feat: add scoped reset/rewind to Store"
```

---

### Task 10: CLI (Typer) wrapping the Store

**Files:**
- Create: `src/juku/cli.py`
- Test: `tests/test_cli.py`

The CLI is a thin Typer app. Each command opens a `Store` at `--db` (default `.juku/state.db`), calls one method, and prints a result. `register` reads a JSON manifest (the artifact the future `learn-create` skill will emit). Dates default to `datetime.date.today()` but accept `--today` for testing.

Manifest schema:
```json
{
  "slug": "pytorch",
  "title": "PyTorch",
  "domain": "software",
  "freshness_date": "2026-05-24",
  "concepts": [
    {"key": "tensors.creation", "title": "Creating tensors", "order_index": 1}
  ]
}
```

- [ ] **Step 1: Write the failing test**

`tests/test_cli.py`:
```python
import json

from typer.testing import CliRunner

from juku.cli import app

runner = CliRunner()

MANIFEST = {
    "slug": "pytorch",
    "title": "PyTorch",
    "domain": "software",
    "freshness_date": "2026-05-24",
    "concepts": [
        {"key": "tensors.creation", "title": "Creating tensors", "order_index": 1},
        {"key": "tensors.broadcasting", "title": "Broadcasting", "order_index": 2},
    ],
}


def _write_manifest(tmp_path):
    path = tmp_path / "pytorch.json"
    path.write_text(json.dumps(MANIFEST))
    return path


def test_register_and_status(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    result = runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    assert result.exit_code == 0
    status = runner.invoke(app, ["status", "pytorch", "--db", str(db)])
    assert status.exit_code == 0
    assert "tensors.creation" in status.stdout
    assert "not_started" in status.stdout


def test_next_and_grade_and_due(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])

    nxt = runner.invoke(app, ["next", "pytorch", "--db", str(db)])
    assert "tensors.creation" in nxt.stdout

    graded = runner.invoke(
        app,
        [
            "grade",
            "pytorch",
            "tensors.creation",
            "--result",
            "pass",
            "--db",
            str(db),
            "--today",
            "2026-05-24",
        ],
    )
    assert graded.exit_code == 0
    assert "mastered" in graded.stdout

    due = runner.invoke(
        app, ["due", "--db", str(db), "--today", "2026-05-25"]
    )
    assert "tensors.creation" in due.stdout


def test_reset_course(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    runner.invoke(
        app,
        ["grade", "pytorch", "tensors.creation", "--result", "pass", "--db", str(db)],
    )
    reset = runner.invoke(app, ["reset", "--course", "pytorch", "--db", str(db)])
    assert reset.exit_code == 0
    status = runner.invoke(app, ["status", "pytorch", "--db", str(db)])
    assert "mastered" not in status.stdout
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_cli.py -v`
Expected: FAIL with "No module named 'juku.cli'"

- [ ] **Step 3: Create `src/juku/cli.py`**

```python
"""
Command-line interface for Juku state bookkeeping.

This is internal plumbing invoked by Claude, not a user-facing surface.
"""

import datetime
import json
from pathlib import Path
from typing import Optional

import typer

from juku.constants import DEFAULT_DB_PATH
from juku.enums import DomainType, ReviewGrade
from juku.exceptions import JukuError, ManifestError
from juku.models import Concept, CourseMeta
from juku.store import Store

app = typer.Typer(help="Juku learning-state bookkeeping.")


def _store(db: Path) -> Store:
    """
    Open a store and ensure its schema exists.
    """
    store = Store(db)
    store.init_schema()
    return store


def _parse_today(today: Optional[str]) -> datetime.date:
    """
    Return the provided ISO date or today's date.
    """
    return datetime.date.fromisoformat(today) if today else datetime.date.today()


def _load_manifest(path: Path) -> tuple[CourseMeta, list[Concept]]:
    """
    Read and validate a course manifest into a CourseMeta and concepts.
    """
    try:
        data = json.loads(path.read_text())
        slug = data["slug"]
        meta = CourseMeta(
            slug=slug,
            title=data["title"],
            domain=DomainType(data["domain"]),
            created_at=datetime.date.today(),
            freshness_date=datetime.date.fromisoformat(data["freshness_date"]),
        )
        concepts = [
            Concept(
                course_slug=slug,
                key=item["key"],
                title=item["title"],
                order_index=item["order_index"],
            )
            for item in data["concepts"]
        ]
    except (KeyError, ValueError) as exc:
        raise ManifestError(str(exc)) from exc
    return meta, concepts


@app.command()
def register(
    manifest: Path,
    db: Path = typer.Option(DEFAULT_DB_PATH),
) -> None:
    """
    Register a course and its concepts from a JSON manifest.
    """
    store = _store(db)
    try:
        meta, concepts = _load_manifest(manifest)
        store.register_course(meta, concepts)
        typer.echo(f"registered {meta.slug}: {len(concepts)} concepts")
    except JukuError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


@app.command()
def status(
    course: str,
    db: Path = typer.Option(DEFAULT_DB_PATH),
) -> None:
    """
    Print the mastery status of every concept in a course.
    """
    store = _store(db)
    try:
        for state in store.concept_states(course):
            due = state.schedule.due_date.isoformat() if state.schedule.due_date else "-"
            typer.echo(
                f"{state.concept.order_index:>3} {state.concept.key:<30} "
                f"{state.status.value:<12} due={due}"
            )
    except JukuError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


@app.command()
def next(
    course: str,
    db: Path = typer.Option(DEFAULT_DB_PATH),
) -> None:
    """
    Print the next unmastered concept for a course.
    """
    store = _store(db)
    try:
        concept = store.next_unmastered(course)
        typer.echo(concept.key if concept else "all concepts mastered")
    except JukuError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


@app.command()
def grade(
    course: str,
    concept: str,
    result: str = typer.Option(..., help="pass or fail"),
    db: Path = typer.Option(DEFAULT_DB_PATH),
    today: Optional[str] = typer.Option(None),
) -> None:
    """
    Record a grading outcome for a concept.
    """
    store = _store(db)
    try:
        state = store.grade(
            course, concept, ReviewGrade.from_result(result), _parse_today(today)
        )
        typer.echo(f"{concept}: {state.status.value}")
    except JukuError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


@app.command()
def due(
    db: Path = typer.Option(DEFAULT_DB_PATH),
    today: Optional[str] = typer.Option(None),
) -> None:
    """
    Print all concepts due for review on or before today.
    """
    store = _store(db)
    try:
        for state in store.due_concepts(_parse_today(today)):
            typer.echo(f"{state.concept.course_slug}:{state.concept.key}")
    finally:
        store.close()


@app.command()
def reset(
    course: Optional[str] = typer.Option(None),
    from_concept: Optional[str] = typer.Option(None),
    db: Path = typer.Option(DEFAULT_DB_PATH),
) -> None:
    """
    Reset learning state at system, course, or concept scope.
    """
    store = _store(db)
    try:
        store.reset(course_slug=course, from_concept_key=from_concept)
        typer.echo("reset complete")
    except JukuError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


if __name__ == "__main__":
    app()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_cli.py -v`
Expected: PASS

- [ ] **Step 5: Run the full suite and Ruff**

Run:
```bash
conda run -n juku pytest -v
conda run -n juku ruff format .
conda run -n juku ruff check .
```
Expected: all tests PASS; Ruff reports no errors (it may reformat files).

- [ ] **Step 6: Commit**

```bash
git add src/juku/cli.py tests/test_cli.py
git commit -m "feat: add Typer CLI wrapping the Store"
```

---

## Notes for later slices (out of scope here)

- The `register` manifest is the contract the `learn-create` skill (Slice 2) will emit alongside the markdown course content.
- `.juku/state.db` is committed to git per the design; add it explicitly with `git add -f` if a global gitignore would otherwise exclude it.
- The `next` command name shadows the Python builtin `next` only as a Typer command function name; this is contained to `cli.py` and does not affect the package.
