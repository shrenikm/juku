import datetime

from juku.enums import DomainType, Rating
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
    assert store.due_concepts(NOW) == []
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
