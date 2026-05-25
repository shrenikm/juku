import datetime
from pathlib import Path

import pytest

from juku.enums import DomainType, MasteryStatus, ReviewGrade
from juku.exceptions import ConceptNotFoundError
from juku.models import Concept, CourseMeta
from juku.store import Store

TODAY = datetime.date(2026, 5, 24)


def _meta(slug: str) -> CourseMeta:
    return CourseMeta(
        slug=slug,
        title=slug.title(),
        domain=DomainType.SOFTWARE,
        created_at=TODAY,
        freshness_date=TODAY,
    )


def _concepts(slug: str) -> list[Concept]:
    return [
        Concept(course_slug=slug, key="a", title="A", order_index=1),
        Concept(course_slug=slug, key="b", title="B", order_index=2),
        Concept(course_slug=slug, key="c", title="C", order_index=3),
    ]


def _store(tmp_path: Path) -> Store:
    store = Store(tmp_path / "state.db")
    store.init_schema()
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    store.register_course(_meta("math"), _concepts("math"))
    for key in ("a", "b", "c"):
        store.grade("pytorch", key, ReviewGrade.PASS, TODAY)
        store.grade("math", key, ReviewGrade.PASS, TODAY)
    return store


def _statuses(store: Store, slug: str) -> dict[str, MasteryStatus]:
    return {s.concept.key: s.status for s in store.concept_states(slug)}


def test_reset_whole_system(tmp_path):
    store = _store(tmp_path)
    store.reset()
    assert all(
        v is MasteryStatus.NOT_STARTED for v in _statuses(store, "pytorch").values()
    )
    assert all(
        v is MasteryStatus.NOT_STARTED for v in _statuses(store, "math").values()
    )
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


def test_reset_from_unknown_concept_raises(tmp_path: Path) -> None:
    store = _store(tmp_path)
    with pytest.raises(ConceptNotFoundError):
        store.reset(course_slug="pytorch", from_concept_key="zzz")
    store.close()


def test_reset_clears_schedule_fields_not_just_status(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.reset(course_slug="pytorch")
    state = store.concept_states("pytorch")[0]
    assert state.status is MasteryStatus.NOT_STARTED
    assert state.attempts == 0
    assert state.schedule.repetitions == 0
    assert state.schedule.interval_days == 0
    assert state.schedule.due_date is None
    assert state.last_assessed is None
    assert state.schedule.ease_factor == 2.5
    store.close()


def test_reset_from_first_concept_clears_all(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.reset(course_slug="pytorch", from_concept_key="a")
    statuses = _statuses(store, "pytorch")
    assert all(v is MasteryStatus.NOT_STARTED for v in statuses.values())
    store.close()


def test_reset_from_concept_without_course_raises(tmp_path: Path) -> None:
    store = _store(tmp_path)
    with pytest.raises(ValueError):
        store.reset(from_concept_key="b")
    store.close()
