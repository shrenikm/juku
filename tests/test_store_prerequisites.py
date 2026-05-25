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


def test_diamond_parallel_unlock(tmp_path):
    meta = CourseMeta(
        slug="d",
        title="D",
        domain=DomainType.SOFTWARE,
        created_at=datetime.date(2026, 5, 25),
        freshness_date=datetime.date(2026, 5, 25),
    )
    concepts = [
        Concept(course_slug="d", key="a", title="A", order_index=1),
        Concept(course_slug="d", key="b", title="B", order_index=2),
        Concept(course_slug="d", key="c", title="C", order_index=3),
        Concept(course_slug="d", key="e", title="E", order_index=4),
    ]
    # diamond: b and c require a; e requires both b and c.
    prereqs = {"a": [], "b": ["a"], "c": ["a"], "e": ["b", "c"]}
    store = Store(tmp_path / "state.db")
    store.init_schema()
    store.register_course(meta, concepts, prereqs)
    assert [x.key for x in store.available_concepts("d")] == ["a"]
    store.grade("d", "a", Rating.GOOD, NOW)
    # both b and c unlock together, in order_index order; e still locked.
    assert [x.key for x in store.available_concepts("d")] == ["b", "c"]
    store.grade("d", "b", Rating.GOOD, NOW)
    assert [x.key for x in store.available_concepts("d")] == ["c"]
    store.grade("d", "c", Rating.GOOD, NOW)
    assert [x.key for x in store.available_concepts("d")] == ["e"]
    store.close()
