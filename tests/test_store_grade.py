import datetime
import sqlite3

import pytest

from juku.enums import DomainType, MasteryStatus, Rating
from juku.exceptions import ConceptNotFoundError
from juku.models import Concept, CourseMeta
from juku.store import Store

NOW = datetime.datetime(2026, 5, 24, 12, 0, 0, tzinfo=datetime.UTC)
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


def _store_at(db_path):
    store = Store(db_path)
    store.init_schema()
    store.register_course(META, CONCEPTS)
    return store


def _store(tmp_path):
    return _store_at(tmp_path / "state.db")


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


def test_again_after_mastered_demotes_to_learning(tmp_path):
    store = _store(tmp_path)
    store.grade("pytorch", "tensors.creation", Rating.GOOD, NOW)
    later = NOW + datetime.timedelta(days=5)
    state = store.grade("pytorch", "tensors.creation", Rating.AGAIN, later)
    assert state.status is MasteryStatus.LEARNING
    # A demoted concept resurfaces through the gate, never the due queue.
    assert store.next_unmastered("pytorch").key == "tensors.creation"
    far_future = later + datetime.timedelta(days=3650)
    assert store.due_concepts(far_future) == []
    store.close()


def test_hard_marks_mastered(tmp_path):
    store = _store(tmp_path)
    state = store.grade("pytorch", "tensors.creation", Rating.HARD, NOW)
    assert state.status is MasteryStatus.MASTERED
    assert state.schedule.due is not None and state.schedule.due > NOW
    store.close()


def test_grade_self_heals_card_stuck_in_learning_state(tmp_path):
    # Cards persisted by the old scheduler are parked in the minute-scale Learning
    # state (fsrs_state=1) with a sub-day due. Grading one under the fixed scheduler
    # must graduate it to Review (fsrs_state=2) with a day-scale due.
    db_path = tmp_path / "state.db"
    store = _store_at(db_path)
    store.grade("pytorch", "tensors.creation", Rating.GOOD, NOW)
    store.close()

    con = sqlite3.connect(db_path)
    con.execute(
        "UPDATE concept_state SET fsrs_state = 1, step = 0, due = ?",
        ((NOW + datetime.timedelta(minutes=10)).isoformat(),),
    )
    con.commit()
    con.close()

    store = Store(db_path)
    later = NOW + datetime.timedelta(days=1)
    state = store.grade("pytorch", "tensors.creation", Rating.GOOD, later)
    assert state.schedule.state == 2
    assert state.schedule.due - later >= datetime.timedelta(days=1)
    store.close()
