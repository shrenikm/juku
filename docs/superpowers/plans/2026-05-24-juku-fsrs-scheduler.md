# FSRS Scheduler Engine Swap Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the SM-2 scheduler in the `juku` package with FSRS via the `py-fsrs` library, updating the rating model, schedule model, store schema, and CLI accordingly.

**Architecture:** `scheduler.py` becomes a thin, deterministic pure wrapper over `fsrs.Scheduler` (with fuzzing disabled). `ReviewSchedule` holds FSRS card state (stability/difficulty/due/last_review/state/step). The store persists those as typed nullable columns and queries the review queue by `due <= now`. Ratings move from binary pass/fail to FSRS's 4-level `Rating`. Time is timezone-aware UTC throughout.

**Tech Stack:** Python 3.12, attrs (frozen), `fsrs==6.3.1`, stdlib sqlite3, Typer, pytest, Ruff.

**Spec:** `docs/superpowers/specs/2026-05-24-juku-fsrs-scheduler-design.md`

---

## Background: the installed `py-fsrs` (6.3.1) API

Confirmed by introspection; implement against this exact surface:

- `from fsrs import Scheduler, Card, Rating, State`
- `Rating`: `Again=1, Hard=2, Good=3, Easy=4` (IntEnum)
- `State`: `Learning=1, Review=2, Relearning=3` (IntEnum)
- `Card(card_id=None, state=State.Learning, step=None, stability=None, difficulty=None, due=None, last_review=None)`. A fresh `Card()` has `step=0`, `stability=None`, `difficulty=None`, `due=<now UTC>`, `last_review=None`, `state=State.Learning`.
- `Scheduler(parameters=..., desired_retention=0.9, learning_steps=(60s,600s), relearning_steps=(600s,), maximum_interval=36500, enable_fuzzing=True)`. **We construct it with `enable_fuzzing=False` for deterministic scheduling.**
- `scheduler.review_card(card, rating, review_datetime=None) -> (Card, ReviewLog)`. `review_datetime` must be timezone-aware UTC.
- `Card.to_dict()` / `Card.from_dict()` exist; keys are `card_id, state, step, stability, difficulty, due, last_review`.

We do NOT persist `card_id` (scheduling math does not depend on it); we reconstruct a `Card` from our stored fields with `card_id=None`.

---

## File Structure

- `pyproject.toml` — add `fsrs==6.3.1` to dependencies.
- `src/juku/constants.py` — remove SM-2 constants; add `DESIRED_RETENTION`, `ENABLE_FUZZING`.
- `src/juku/enums.py` — replace `ReviewGrade` with `Rating`; keep `DomainType`, `MasteryStatus`.
- `src/juku/models.py` — redefine `ReviewSchedule` with FSRS fields; `ConceptState` drops `last_assessed` (FSRS `last_review` lives in the schedule).
- `src/juku/scheduler.py` — replace SM-2 with a pure `py-fsrs` wrapper.
- `src/juku/store.py` — rewritten atomically: new `concept_state` schema and all FSRS-affected methods.
- `src/juku/cli.py` — `grade --rating`, `due --now`, `status` prints FSRS due, `_parse_now` helper.
- `tests/` — rewrite `test_scheduler.py`; update `test_enums.py`, `test_models.py`, `test_store_*.py`, `test_cli.py`. `test_store_init.py` is unchanged (table names are identical).

This is a single cohesive subsystem (the scheduling engine); one plan is appropriate. `store.py` is rewritten in one task because its import block and method bodies must stay internally consistent through the SM-2 -> FSRS swap.

---

### Task 1: Add the fsrs dependency

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Add fsrs to dependencies**

In `pyproject.toml`, update the `[project]` `dependencies` list:
```toml
dependencies = [
    "attrs==24.3.0",
    "typer==0.15.1",
    "fsrs==6.3.1",
]
```

- [ ] **Step 2: Install into the env**

Run: `conda run -n juku uv pip install -e ".[dev]"`
Expected: succeeds; `fsrs==6.3.1` present. If 6.3.1 is unavailable, pin the latest 6.x and verify the API in the Background section still matches via `conda run -n juku python -c "import inspect,fsrs;print(inspect.signature(fsrs.Scheduler.__init__));print(inspect.signature(fsrs.Scheduler.review_card))"`.

- [ ] **Step 3: Verify import**

Run: `conda run -n juku python -c "from fsrs import Scheduler, Card, Rating, State; print('ok')"`
Expected: prints `ok`

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml
git commit -m "build: add fsrs dependency"
```

---

### Task 2: Constants

**Files:**
- Modify: `src/juku/constants.py`

- [ ] **Step 1: Replace the SM-2 constants**

Rewrite `src/juku/constants.py` entirely:
```python
"""
Project-wide constants for Juku.
"""

from pathlib import Path

DEFAULT_DB_PATH = Path(".juku") / "state.db"

DESIRED_RETENTION = 0.9
ENABLE_FUZZING = False
```

- [ ] **Step 2: Verify the constants load**

Run: `conda run -n juku python -c "import juku.constants as c; print(c.DESIRED_RETENTION, c.ENABLE_FUZZING)"`
Expected: prints `0.9 False`

(Other modules still importing the old constants will be fixed in later tasks; the package will not fully import until Task 6. That is expected mid-refactor.)

- [ ] **Step 3: Commit**

```bash
git add src/juku/constants.py
git commit -m "refactor: replace SM-2 constants with FSRS constants"
```

---

### Task 3: Rating enum

**Files:**
- Modify: `src/juku/enums.py`
- Test: `tests/test_enums.py`

- [ ] **Step 1: Update the failing test**

Rewrite `tests/test_enums.py` entirely:
```python
from juku.enums import DomainType, MasteryStatus, Rating


def test_domain_type_values():
    assert DomainType.THEORY.value == "theory"
    assert DomainType.SOFTWARE.value == "software"
    assert DomainType.OTHER.value == "other"


def test_mastery_status_values():
    assert MasteryStatus.NOT_STARTED.value == "not_started"
    assert MasteryStatus.LEARNING.value == "learning"
    assert MasteryStatus.MASTERED.value == "mastered"


def test_rating_values_match_fsrs():
    import fsrs

    assert Rating.AGAIN.value == fsrs.Rating.Again.value == 1
    assert Rating.HARD.value == fsrs.Rating.Hard.value == 2
    assert Rating.GOOD.value == fsrs.Rating.Good.value == 3
    assert Rating.EASY.value == fsrs.Rating.Easy.value == 4


def test_rating_from_result_string():
    assert Rating.from_result("again") is Rating.AGAIN
    assert Rating.from_result("good") is Rating.GOOD
    assert Rating.from_result("  EASY  ") is Rating.EASY


def test_rating_is_mastered():
    assert Rating.AGAIN.is_mastered() is False
    assert Rating.HARD.is_mastered() is True
    assert Rating.GOOD.is_mastered() is True
    assert Rating.EASY.is_mastered() is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_enums.py -v`
Expected: FAIL with `ImportError: cannot import name 'Rating'`

- [ ] **Step 3: Implement the Rating enum**

Rewrite `src/juku/enums.py` entirely (keep `DomainType` and `MasteryStatus`; replace `ReviewGrade` with `Rating`):
```python
"""
Enumerations for Juku categorical values.
"""

from enum import Enum, IntEnum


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


class Rating(IntEnum):
    """
    A review outcome on the FSRS 4-level scale. Values match fsrs.Rating.
    """

    AGAIN = 1
    HARD = 2
    GOOD = 3
    EASY = 4

    @classmethod
    def from_result(cls, result: str) -> "Rating":
        """
        Parse a CLI-style rating string (again/hard/good/easy) into a Rating.
        """
        return cls[result.strip().upper()]

    def is_mastered(self) -> bool:
        """
        Return whether this rating counts as mastering the concept.

        Any rating except AGAIN means the rubric was satisfied.
        """
        return self is not Rating.AGAIN
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_enums.py -v`
Expected: PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
git add src/juku/enums.py tests/test_enums.py
git commit -m "refactor: replace ReviewGrade with FSRS Rating enum"
```

---

### Task 4: ReviewSchedule model (FSRS card state)

**Files:**
- Modify: `src/juku/models.py`
- Test: `tests/test_models.py`

- [ ] **Step 1: Update the failing test**

Rewrite `tests/test_models.py` entirely:
```python
import datetime

import attrs
import pytest

from juku.enums import DomainType, MasteryStatus
from juku.models import Concept, ConceptState, CourseMeta, ReviewSchedule


def test_models_are_frozen():
    concept = Concept(
        course_slug="pytorch",
        key="tensors.creation",
        title="Creating tensors",
        order_index=1,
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


def test_review_schedule_initial_is_never_reviewed():
    schedule = ReviewSchedule.initial()
    assert schedule.stability is None
    assert schedule.difficulty is None
    assert schedule.due is None
    assert schedule.last_review is None
    assert schedule.state is None
    assert schedule.step is None


def test_review_schedule_is_new_when_never_reviewed():
    assert ReviewSchedule.initial().is_new() is True


def test_review_schedule_is_not_new_after_review():
    schedule = ReviewSchedule(
        stability=3.0,
        difficulty=5.0,
        due=datetime.datetime(2026, 5, 25, tzinfo=datetime.timezone.utc),
        last_review=datetime.datetime(2026, 5, 24, tzinfo=datetime.timezone.utc),
        state=2,
        step=0,
    )
    assert schedule.is_new() is False


def test_concept_state_composition():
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
    )
    assert state.status is MasteryStatus.NOT_STARTED
    assert state.schedule.is_new() is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_models.py -v`
Expected: FAIL (ReviewSchedule lacks `is_new`/new fields; ConceptState signature changed)

- [ ] **Step 3: Implement the models**

Rewrite `src/juku/models.py` entirely (keep `CourseMeta` and `Concept`; replace `ReviewSchedule`; drop `last_assessed` from `ConceptState`):
```python
"""
Frozen domain models for Juku state.
"""

import datetime

import attrs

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
    FSRS card state for a concept. All fields are None until the first review.
    """

    stability: float | None
    difficulty: float | None
    due: datetime.datetime | None
    last_review: datetime.datetime | None
    state: int | None
    step: int | None

    @classmethod
    def initial(cls) -> "ReviewSchedule":
        """
        Return the never-reviewed schedule (no FSRS card yet).
        """
        return cls(
            stability=None,
            difficulty=None,
            due=None,
            last_review=None,
            state=None,
            step=None,
        )

    def is_new(self) -> bool:
        """
        Return whether this concept has never been reviewed.
        """
        return self.last_review is None


@attrs.frozen
class ConceptState:
    """
    The full dynamic state of a concept: mastery plus FSRS schedule.
    """

    concept: Concept
    status: MasteryStatus
    attempts: int
    schedule: ReviewSchedule
```

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_models.py -v`
Expected: PASS (6 tests)

- [ ] **Step 5: Commit**

```bash
git add src/juku/models.py tests/test_models.py
git commit -m "refactor: redefine ReviewSchedule as FSRS card state"
```

---

### Task 5: FSRS scheduler wrapper

**Files:**
- Modify: `src/juku/scheduler.py`
- Test: `tests/test_scheduler.py`

This is the core. The wrapper is pure and deterministic (fuzzing disabled). Tests assert behavioral properties, not library magic numbers.

- [ ] **Step 1: Write the failing tests**

Rewrite `tests/test_scheduler.py` entirely:
```python
import datetime

from juku.enums import Rating
from juku.models import ReviewSchedule
from juku.scheduler import compute_next_review

NOW = datetime.datetime(2026, 5, 24, 12, 0, 0, tzinfo=datetime.timezone.utc)


def test_good_review_of_new_concept_sets_future_due_and_memory():
    result = compute_next_review(ReviewSchedule.initial(), Rating.GOOD, NOW)
    assert result.due is not None and result.due > NOW
    assert result.stability is not None
    assert result.difficulty is not None
    assert result.last_review == NOW
    assert result.is_new() is False


def test_due_datetimes_are_timezone_aware_utc():
    result = compute_next_review(ReviewSchedule.initial(), Rating.GOOD, NOW)
    assert result.due.tzinfo is not None
    assert result.due.utcoffset() == datetime.timedelta(0)


def test_rating_ordering_again_is_soonest_easy_is_latest():
    again = compute_next_review(ReviewSchedule.initial(), Rating.AGAIN, NOW)
    good = compute_next_review(ReviewSchedule.initial(), Rating.GOOD, NOW)
    easy = compute_next_review(ReviewSchedule.initial(), Rating.EASY, NOW)
    assert again.due <= good.due <= easy.due


def test_repeated_good_reviews_increase_stability():
    first = compute_next_review(ReviewSchedule.initial(), Rating.GOOD, NOW)
    later = NOW + datetime.timedelta(days=10)
    second = compute_next_review(first, Rating.GOOD, later)
    assert second.stability > first.stability


def test_deterministic_no_fuzzing():
    a = compute_next_review(ReviewSchedule.initial(), Rating.EASY, NOW)
    b = compute_next_review(ReviewSchedule.initial(), Rating.EASY, NOW)
    assert a.due == b.due
    assert a.stability == b.stability


def test_does_not_mutate_input():
    initial = ReviewSchedule.initial()
    compute_next_review(initial, Rating.GOOD, NOW)
    assert initial.is_new() is True
    assert initial.due is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `conda run -n juku pytest tests/test_scheduler.py -v`
Expected: FAIL (signature/behavior changed; `compute_next_review` still SM-2)

- [ ] **Step 3: Implement the FSRS wrapper**

Rewrite `src/juku/scheduler.py` entirely:
```python
"""
FSRS spaced-repetition scheduling, implemented as a pure wrapper over py-fsrs.
"""

import datetime

from fsrs import Card, Rating as FsrsRating, Scheduler, State

from juku.constants import DESIRED_RETENTION, ENABLE_FUZZING
from juku.enums import Rating
from juku.models import ReviewSchedule

# A single module-level scheduler. Fuzzing is disabled so scheduling is
# deterministic and therefore testable.
_SCHEDULER = Scheduler(
    desired_retention=DESIRED_RETENTION, enable_fuzzing=ENABLE_FUZZING
)


def _to_card(schedule: ReviewSchedule) -> Card:
    """
    Build an fsrs.Card from our stored schedule, or a fresh card if new.
    """
    if schedule.is_new():
        return Card()
    return Card(
        state=State(schedule.state),
        step=schedule.step,
        stability=schedule.stability,
        difficulty=schedule.difficulty,
        due=schedule.due,
        last_review=schedule.last_review,
    )


def _from_card(card: Card) -> ReviewSchedule:
    """
    Map an fsrs.Card back into our frozen ReviewSchedule.
    """
    return ReviewSchedule(
        stability=card.stability,
        difficulty=card.difficulty,
        due=card.due,
        last_review=card.last_review,
        state=int(card.state),
        step=card.step,
    )


def compute_next_review(
    current: ReviewSchedule, rating: Rating, now: datetime.datetime
) -> ReviewSchedule:
    """
    Return the FSRS schedule after reviewing a concept at the given UTC time.

    `now` must be timezone-aware UTC. `current` is not mutated.
    """
    card = _to_card(current)
    new_card, _ = _SCHEDULER.review_card(
        card, FsrsRating(int(rating)), review_datetime=now
    )
    return _from_card(new_card)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `conda run -n juku pytest tests/test_scheduler.py -v`
Expected: PASS (6 tests)

- [ ] **Step 5: Verify the pure modules import cleanly**

Run: `conda run -n juku python -c "import juku.scheduler, juku.models, juku.enums, juku.constants; print('ok')"`
Expected: prints `ok` (note: `juku.store` is still broken until Task 6)

- [ ] **Step 6: Commit**

```bash
git add src/juku/scheduler.py tests/test_scheduler.py
git commit -m "feat: replace SM-2 scheduler with FSRS wrapper"
```

---

### Task 6: Store (atomic FSRS rewrite)

**Files:**
- Modify: `src/juku/store.py`
- Test: `tests/test_store_register.py`, `tests/test_store_grade.py`, `tests/test_store_queries.py`, `tests/test_store_reset.py`

`store.py` is rewritten in one task: its import block, `concept_state` schema, and every FSRS-affected method must change together to keep the file importable and Ruff-clean. `test_store_init.py` is unchanged.

- [ ] **Step 1: Update the four store test files**

Rewrite `tests/test_store_register.py`:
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
    Concept(
        course_slug="pytorch",
        key="tensors.creation",
        title="Creating tensors",
        order_index=1,
    ),
    Concept(
        course_slug="pytorch",
        key="tensors.broadcasting",
        title="Broadcasting",
        order_index=2,
    ),
]


def _store(tmp_path):
    store = Store(tmp_path / "state.db")
    store.init_schema()
    return store


def test_register_then_read_states(tmp_path):
    store = _store(tmp_path)
    store.register_course(META, CONCEPTS)
    states = store.concept_states("pytorch")
    assert [s.concept.key for s in states] == [
        "tensors.creation",
        "tensors.broadcasting",
    ]
    assert all(s.status is MasteryStatus.NOT_STARTED for s in states)
    assert all(s.schedule.is_new() for s in states)
    assert all(s.attempts == 0 for s in states)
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


def test_concept_states_ordered_by_order_index_not_insertion(tmp_path):
    store = _store(tmp_path)
    meta = CourseMeta(
        slug="math",
        title="Math",
        domain=DomainType.THEORY,
        created_at=datetime.date(2026, 5, 24),
        freshness_date=datetime.date(2026, 5, 24),
    )
    concepts = [
        Concept(course_slug="math", key="second", title="Second", order_index=2),
        Concept(course_slug="math", key="first", title="First", order_index=1),
    ]
    store.register_course(meta, concepts)
    states = store.concept_states("math")
    assert [s.concept.order_index for s in states] == [1, 2]
    store.close()
```

Rewrite `tests/test_store_grade.py`:
```python
import datetime

import pytest

from juku.enums import DomainType, MasteryStatus, Rating
from juku.exceptions import ConceptNotFoundError
from juku.models import Concept, CourseMeta
from juku.store import Store

NOW = datetime.datetime(2026, 5, 24, 12, 0, 0, tzinfo=datetime.timezone.utc)
META = CourseMeta(
    slug="pytorch",
    title="PyTorch",
    domain=DomainType.SOFTWARE,
    created_at=datetime.date(2026, 5, 24),
    freshness_date=datetime.date(2026, 5, 24),
)
CONCEPTS = [
    Concept(
        course_slug="pytorch",
        key="tensors.creation",
        title="Creating tensors",
        order_index=1,
    ),
]


def _store(tmp_path):
    store = Store(tmp_path / "state.db")
    store.init_schema()
    store.register_course(META, CONCEPTS)
    return store


def test_good_marks_mastered_and_schedules(tmp_path):
    store = _store(tmp_path)
    state = store.grade("pytorch", "tensors.creation", Rating.GOOD, NOW)
    assert state.status is MasteryStatus.MASTERED
    assert state.attempts == 1
    assert state.schedule.due is not None and state.schedule.due > NOW
    assert state.schedule.last_review == NOW
    assert state.schedule.stability is not None
    store.close()


def test_again_marks_learning(tmp_path):
    store = _store(tmp_path)
    state = store.grade("pytorch", "tensors.creation", Rating.AGAIN, NOW)
    assert state.status is MasteryStatus.LEARNING
    assert state.attempts == 1
    store.close()


def test_attempts_increment_across_reviews(tmp_path):
    store = _store(tmp_path)
    store.grade("pytorch", "tensors.creation", Rating.GOOD, NOW)
    state = store.grade(
        "pytorch", "tensors.creation", Rating.GOOD, NOW + datetime.timedelta(days=10)
    )
    assert state.attempts == 2
    store.close()


def test_grade_persists_across_connections(tmp_path):
    db_path = tmp_path / "state.db"
    store = Store(db_path)
    store.init_schema()
    store.register_course(META, CONCEPTS)
    store.grade("pytorch", "tensors.creation", Rating.GOOD, NOW)
    store.close()

    reopened = Store(db_path)
    reloaded = reopened.concept_states("pytorch")[0]
    assert reloaded.status is MasteryStatus.MASTERED
    assert reloaded.schedule.stability is not None
    assert reloaded.schedule.due is not None and reloaded.schedule.due > NOW
    assert reloaded.schedule.last_review == NOW
    reopened.close()


def test_grade_unknown_concept_raises(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(ConceptNotFoundError):
        store.grade("pytorch", "does.not.exist", Rating.GOOD, NOW)
    store.close()
```

Rewrite `tests/test_store_queries.py`:
```python
import datetime

from juku.enums import DomainType, Rating
from juku.models import Concept, CourseMeta
from juku.store import Store

NOW = datetime.datetime(2026, 5, 24, 12, 0, 0, tzinfo=datetime.timezone.utc)


def _meta(slug):
    return CourseMeta(
        slug=slug,
        title=slug.title(),
        domain=DomainType.SOFTWARE,
        created_at=datetime.date(2026, 5, 24),
        freshness_date=datetime.date(2026, 5, 24),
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
    store.grade("pytorch", "a", Rating.GOOD, NOW)
    assert store.next_unmastered("pytorch").key == "b"
    store.close()


def test_next_unmastered_none_when_all_mastered(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    store.grade("pytorch", "a", Rating.GOOD, NOW)
    store.grade("pytorch", "b", Rating.GOOD, NOW)
    assert store.next_unmastered("pytorch") is None
    store.close()


def test_due_concepts_respects_now_boundary_across_courses(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    store.register_course(_meta("math"), _concepts("math"))
    store.grade("pytorch", "a", Rating.EASY, NOW)
    store.grade("math", "a", Rating.EASY, NOW)
    # Due is strictly in the future, so nothing is due at review time.
    assert store.due_concepts(NOW) == []
    # Far enough ahead, both mastered concepts are due.
    future = NOW + datetime.timedelta(days=3650)
    due_keys = {
        (s.concept.course_slug, s.concept.key) for s in store.due_concepts(future)
    }
    assert due_keys == {("pytorch", "a"), ("math", "a")}
    store.close()


def test_courses_sorted_by_slug(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("zebra"), _concepts("zebra"))
    store.register_course(_meta("alpha"), _concepts("alpha"))
    assert [c.slug for c in store.courses()] == ["alpha", "zebra"]
    store.close()
```

Rewrite `tests/test_store_reset.py`:
```python
import datetime

import pytest

from juku.enums import DomainType, MasteryStatus, Rating
from juku.exceptions import ConceptNotFoundError
from juku.models import Concept, CourseMeta
from juku.store import Store

NOW = datetime.datetime(2026, 5, 24, 12, 0, 0, tzinfo=datetime.timezone.utc)


def _meta(slug):
    return CourseMeta(
        slug=slug,
        title=slug.title(),
        domain=DomainType.SOFTWARE,
        created_at=datetime.date(2026, 5, 24),
        freshness_date=datetime.date(2026, 5, 24),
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
        store.grade("pytorch", key, Rating.GOOD, NOW)
        store.grade("math", key, Rating.GOOD, NOW)
    return store


def _statuses(store, slug):
    return {s.concept.key: s.status for s in store.concept_states(slug)}


def test_reset_whole_system(tmp_path):
    store = _store(tmp_path)
    store.reset()
    for slug in ("pytorch", "math"):
        states = store.concept_states(slug)
        assert all(s.status is MasteryStatus.NOT_STARTED for s in states)
        assert all(s.schedule.is_new() for s in states)
    store.close()


def test_reset_single_course_leaves_others(tmp_path):
    store = _store(tmp_path)
    store.reset(course_slug="pytorch")
    assert all(
        v is MasteryStatus.NOT_STARTED for v in _statuses(store, "pytorch").values()
    )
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


def test_reset_clears_schedule_fields(tmp_path):
    store = _store(tmp_path)
    store.reset(course_slug="pytorch")
    state = store.concept_states("pytorch")[0]
    assert state.schedule.is_new()
    assert state.schedule.stability is None
    assert state.schedule.due is None
    assert state.attempts == 0
    store.close()


def test_reset_from_unknown_concept_raises(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(ConceptNotFoundError):
        store.reset(course_slug="pytorch", from_concept_key="zzz")
    store.close()


def test_reset_from_concept_without_course_raises(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(ValueError):
        store.reset(from_concept_key="b")
    store.close()
```

- [ ] **Step 2: Run the store tests to verify they fail**

Run: `conda run -n juku pytest tests/test_store_register.py tests/test_store_grade.py tests/test_store_queries.py tests/test_store_reset.py -v`
Expected: FAIL (store still SM-2; imports of removed names break it)

- [ ] **Step 3: Rewrite `src/juku/store.py` entirely**

```python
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
from juku.models import Concept, ConceptState, CourseMeta, ReviewSchedule
from juku.scheduler import compute_next_review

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
    stability REAL,
    difficulty REAL,
    due TEXT,
    last_review TEXT,
    fsrs_state INTEGER,
    step INTEGER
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
                    "(concept_id, status, attempts, stability, difficulty, due, "
                    "last_review, fsrs_state, step) "
                    "VALUES (?, ?, 0, NULL, NULL, NULL, NULL, NULL, NULL)",
                    (concept_cursor.lastrowid, MasteryStatus.NOT_STARTED.value),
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
        return self._state_by_concept_id(course_slug, concept_id)

    def next_unmastered(self, course_slug: str) -> Concept | None:
        """
        Return the lowest-order concept not yet mastered, or None.
        """
        for state in self.concept_states(course_slug):
            if state.status is not MasteryStatus.MASTERED:
                return state.concept
        return None

    def due_concepts(self, now: datetime.datetime) -> list[ConceptState]:
        """
        Return mastered concepts whose FSRS due time is on or before now.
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
            return

        course_id = self._course_id(course_slug)
        if from_concept_key is None:
            with self._conn:
                self._conn.execute(
                    base_update + " WHERE concept_id IN "
                    "(SELECT id FROM concepts WHERE course_id = ?)",
                    (*reset_values, course_id),
                )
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
```

- [ ] **Step 4: Run all store tests to verify they pass**

Run: `conda run -n juku pytest tests/test_store_init.py tests/test_store_register.py tests/test_store_grade.py tests/test_store_queries.py tests/test_store_reset.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/juku/store.py tests/test_store_register.py tests/test_store_grade.py tests/test_store_queries.py tests/test_store_reset.py
git commit -m "refactor: rewrite Store for FSRS scheduling"
```

---

### Task 7: CLI (rating + now)

**Files:**
- Modify: `src/juku/cli.py`
- Test: `tests/test_cli.py`

`grade --rating`, `due --now`, `status` prints FSRS due; `_parse_now` replaces `_parse_today`.

- [ ] **Step 1: Update the failing CLI tests**

Rewrite `tests/test_cli.py` entirely:
```python
import json
from pathlib import Path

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


def _write_manifest(tmp_path: Path) -> Path:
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


def test_next_grade_and_due(tmp_path):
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
            "--rating",
            "good",
            "--db",
            str(db),
            "--now",
            "2026-05-24T12:00:00+00:00",
        ],
    )
    assert graded.exit_code == 0
    assert "mastered" in graded.stdout

    due = runner.invoke(
        app, ["due", "--db", str(db), "--now", "2036-05-24T12:00:00+00:00"]
    )
    assert "tensors.creation" in due.stdout


def test_reset_course(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    runner.invoke(
        app,
        ["grade", "pytorch", "tensors.creation", "--rating", "good", "--db", str(db)],
    )
    reset = runner.invoke(app, ["reset", "--course", "pytorch", "--db", str(db)])
    assert reset.exit_code == 0
    status = runner.invoke(app, ["status", "pytorch", "--db", str(db)])
    assert "mastered" not in status.stdout


def test_register_missing_manifest_file_exits_1(tmp_path):
    db = tmp_path / "state.db"
    missing = tmp_path / "does_not_exist.json"
    result = runner.invoke(app, ["register", str(missing), "--db", str(db)])
    assert result.exit_code == 1


def test_status_unknown_course_exits_1(tmp_path):
    db = tmp_path / "state.db"
    result = runner.invoke(app, ["status", "nope", "--db", str(db)])
    assert result.exit_code == 1


def test_grade_invalid_rating_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    result = runner.invoke(
        app,
        ["grade", "pytorch", "tensors.creation", "--rating", "bogus", "--db", str(db)],
    )
    assert result.exit_code == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `conda run -n juku pytest tests/test_cli.py -v`
Expected: FAIL (CLI still has `--result`/`--today`/`ReviewGrade`)

- [ ] **Step 3: Update `src/juku/cli.py`**

(a) Update the enums import: replace `ReviewGrade` with `Rating` in the `from juku.enums import ...` line (it currently imports `DomainType, ReviewGrade`; make it `DomainType, Rating`).

(b) Replace the `_parse_today` helper with `_parse_now`:
```python
def _parse_now(value: str | None) -> datetime.datetime:
    """
    Return the provided ISO-8601 datetime or the current UTC time.
    """
    if value:
        return datetime.datetime.fromisoformat(value)
    return datetime.datetime.now(datetime.timezone.utc)
```

(c) Replace the `status` command body's due display:
```python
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
            due_str = state.schedule.due.isoformat() if state.schedule.due else "-"
            typer.echo(
                f"{state.concept.order_index:>3} {state.concept.key:<30} "
                f"{state.status.value:<12} due={due_str}"
            )
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()
```

(d) Replace the `grade` command:
```python
@app.command()
def grade(
    course: str,
    concept: str,
    rating: str = typer.Option(..., help="again, hard, good, or easy"),
    db: Path = typer.Option(DEFAULT_DB_PATH),
    now: str | None = typer.Option(None),
) -> None:
    """
    Record a review outcome for a concept.
    """
    store = _store(db)
    try:
        state = store.grade(
            course, concept, Rating.from_result(rating), _parse_now(now)
        )
        typer.echo(f"{concept}: {state.status.value}")
    except (JukuError, ValueError, KeyError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()
```
(`Rating.from_result` raises `KeyError` for an unknown rating, so `KeyError` is caught to preserve the uniform error contract.)

(e) Replace the `due` command:
```python
@app.command()
def due(
    db: Path = typer.Option(DEFAULT_DB_PATH),
    now: str | None = typer.Option(None),
) -> None:
    """
    Print all concepts due for review on or before now.
    """
    store = _store(db)
    try:
        for state in store.due_concepts(_parse_now(now)):
            typer.echo(f"{state.concept.course_slug}:{state.concept.key}")
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()
```

(The `register`, `next`, and `reset` commands are unchanged. The module-level imports otherwise stay as they are.)

- [ ] **Step 4: Run test to verify it passes**

Run: `conda run -n juku pytest tests/test_cli.py -v`
Expected: PASS

- [ ] **Step 5: Run the full suite and Ruff**

Run:
```bash
conda run -n juku pytest -v
conda run -n juku ruff format src/ tests/
conda run -n juku ruff check src/ tests/
```
Expected: all tests PASS; Ruff clean (may reformat).

- [ ] **Step 6: Verify no SM-2 stragglers remain**

Run: `grep -rn "ReviewGrade\|ease_factor\|interval_days\|repetitions\|last_assessed\|_parse_date\|--result\|--today\|INITIAL_EASE_FACTOR" src/`
Expected: no output.

Run: `conda run -n juku python -c "import juku.cli, juku.store, juku.scheduler, juku.models, juku.enums, juku.constants; print('ok')"`
Expected: prints `ok`

- [ ] **Step 7: Commit**

```bash
git add src/juku/cli.py tests/test_cli.py
git commit -m "feat: FSRS rating and now semantics in CLI"
```

---

## Notes

- `enable_fuzzing=False` is essential for deterministic tests; do not remove it.
- `due`/`last_review` are stored as ISO-8601 UTC strings via `datetime.isoformat()`; always pass tz-aware UTC datetimes into the store and scheduler. Lexicographic string comparison of these values is chronological because they share a fixed UTC format.
- `card_id` is intentionally not persisted; scheduling depends only on stability/difficulty/state/step/due/last_review.
