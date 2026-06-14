import datetime

from juku.enums import DomainType
from juku.models import Concept, CourseMeta
from juku.store import Store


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


def _count(store, table):
    return store._conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]


def test_deleting_course_cascades_to_concepts_state_and_prereqs(tmp_path):
    store = Store(tmp_path / "state.db")
    store.init_schema()
    store.register_course(_meta("pytorch"), _concepts("pytorch"), {"b": ["a"]})
    assert _count(store, "concepts") == 2
    assert _count(store, "concept_state") == 2
    assert _count(store, "concept_prerequisites") == 1

    with store._conn:
        store._conn.execute("DELETE FROM courses WHERE slug = ?", ("pytorch",))

    assert _count(store, "courses") == 0
    assert _count(store, "concepts") == 0
    assert _count(store, "concept_state") == 0
    assert _count(store, "concept_prerequisites") == 0
    store.close()
