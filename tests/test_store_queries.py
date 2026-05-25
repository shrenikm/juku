import datetime

from juku.enums import DomainType, ReviewGrade
from juku.models import Concept, CourseMeta
from juku.store import Store

TODAY = datetime.date(2026, 5, 24)


def _meta(slug):
    return CourseMeta(
        slug=slug,
        title=slug.title(),
        domain=DomainType.SOFTWARE,
        created_at=TODAY,
        freshness_date=TODAY,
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
    store.grade("pytorch", "a", ReviewGrade.PASS, TODAY)
    assert store.next_unmastered("pytorch").key == "b"
    store.close()


def test_next_unmastered_returns_none_when_all_mastered(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    store.grade("pytorch", "a", ReviewGrade.PASS, TODAY)
    store.grade("pytorch", "b", ReviewGrade.PASS, TODAY)
    assert store.next_unmastered("pytorch") is None
    store.close()


def test_due_concepts_across_courses(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    store.register_course(_meta("math"), _concepts("math"))
    # Master one concept in each; both become due the next day.
    store.grade("pytorch", "a", ReviewGrade.PASS, TODAY)
    store.grade("math", "a", ReviewGrade.PASS, TODAY)
    due_today = store.due_concepts(TODAY)
    assert due_today == []
    due_tomorrow = store.due_concepts(datetime.date(2026, 5, 25))
    due_keys = {(s.concept.course_slug, s.concept.key) for s in due_tomorrow}
    assert due_keys == {("pytorch", "a"), ("math", "a")}
    store.close()


def test_courses_lists_registered_metadata(tmp_path):
    store = _store(tmp_path)
    store.register_course(_meta("pytorch"), _concepts("pytorch"))
    slugs = [c.slug for c in store.courses()]
    assert slugs == ["pytorch"]
    store.close()


def test_courses_sorted_by_slug_with_deserialized_fields(tmp_path):
    store = _store(tmp_path)
    # Register in non-alphabetical order to prove ORDER BY slug.
    store.register_course(_meta("zebra"), _concepts("zebra"))
    store.register_course(_meta("alpha"), _concepts("alpha"))
    metas = store.courses()
    assert [m.slug for m in metas] == ["alpha", "zebra"]
    alpha = metas[0]
    assert alpha.title == "Alpha"
    assert alpha.domain is DomainType.SOFTWARE
    assert alpha.created_at == TODAY
    assert alpha.freshness_date == TODAY
    store.close()
