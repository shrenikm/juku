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


def test_concept_states_ordered_by_order_index_not_insertion(tmp_path):
    store = _store(tmp_path)
    meta = CourseMeta(
        slug="math",
        title="Math",
        domain=DomainType.THEORY,
        created_at=datetime.date(2026, 5, 24),
        freshness_date=datetime.date(2026, 5, 24),
    )
    # Insert in reverse order_index order on purpose.
    concepts = [
        Concept(course_slug="math", key="second", title="Second", order_index=2),
        Concept(course_slug="math", key="first", title="First", order_index=1),
    ]
    store.register_course(meta, concepts)
    states = store.concept_states("math")
    assert [s.concept.order_index for s in states] == [1, 2]
    assert [s.concept.key for s in states] == ["first", "second"]
    store.close()
