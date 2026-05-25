import datetime

import pytest

from juku.enums import DomainType, MasteryStatus, Rating
from juku.exceptions import ConceptNotFoundError
from juku.models import Concept, CourseMeta
from juku.store import Store

NOW = datetime.datetime(2026, 5, 24, 12, 0, 0, tzinfo=datetime.UTC)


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
