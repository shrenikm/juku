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


def test_grade_persists_across_connections(tmp_path):
    db_path = tmp_path / "state.db"
    store = Store(db_path)
    store.init_schema()
    store.register_course(META, CONCEPTS)
    store.grade("pytorch", "tensors.creation", ReviewGrade.PASS, TODAY)
    store.close()

    reopened = Store(db_path)
    reloaded = reopened.concept_states("pytorch")[0]
    assert reloaded.status is MasteryStatus.MASTERED
    assert reloaded.schedule.repetitions == 1
    reopened.close()
