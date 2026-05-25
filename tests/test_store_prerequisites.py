import datetime

from juku.enums import DomainType, Rating
from juku.models import Concept, CourseMeta
from juku.store import Store

NOW = datetime.datetime(2026, 5, 25, 12, 0, 0, tzinfo=datetime.UTC)
META = CourseMeta(
    slug="c",
    title="C",
    domain=DomainType.SOFTWARE,
    created_at=datetime.date(2026, 5, 25),
    freshness_date=datetime.date(2026, 5, 25),
)
CONCEPTS = [
    Concept(course_slug="c", key="a", title="A", order_index=1),
    Concept(course_slug="c", key="b", title="B", order_index=2),
    Concept(course_slug="c", key="cc", title="CC", order_index=3),
]
PREREQS = {"a": [], "b": ["a"], "cc": ["b"]}


def _store(tmp_path):
    store = Store(tmp_path / "state.db")
    store.init_schema()
    store.register_course(META, CONCEPTS, PREREQS)
    return store


def test_only_roots_available_initially(tmp_path):
    store = _store(tmp_path)
    assert [c.key for c in store.available_concepts("c")] == ["a"]
    assert store.next_unmastered("c").key == "a"
    store.close()


def test_mastering_unlocks_dependents(tmp_path):
    store = _store(tmp_path)
    store.grade("c", "a", Rating.GOOD, NOW)
    assert [c.key for c in store.available_concepts("c")] == ["b"]
    store.grade("c", "b", Rating.GOOD, NOW)
    assert [c.key for c in store.available_concepts("c")] == ["cc"]
    store.close()


def test_all_mastered_none_available(tmp_path):
    store = _store(tmp_path)
    for key in ("a", "b", "cc"):
        store.grade("c", key, Rating.GOOD, NOW)
    assert store.available_concepts("c") == []
    assert store.next_unmastered("c") is None
    store.close()


def test_no_prerequisites_all_roots(tmp_path):
    store = Store(tmp_path / "s2.db")
    store.init_schema()
    store.register_course(META, CONCEPTS)
    assert {c.key for c in store.available_concepts("c")} == {"a", "b", "cc"}
    store.close()
