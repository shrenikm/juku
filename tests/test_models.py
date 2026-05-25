import datetime

import attrs
import pytest

from juku.enums import DomainType, MasteryStatus
from juku.models import Concept, ConceptState, CourseMeta, ReviewSchedule


def test_models_are_frozen():
    concept = Concept(
        course_slug="pytorch",
        key="tensors.creation",
        title="Creating tensors",
        order_index=1,
    )
    with pytest.raises(attrs.exceptions.FrozenInstanceError):
        concept.title = "changed"


def test_course_meta_fields():
    meta = CourseMeta(
        slug="pytorch",
        title="PyTorch",
        domain=DomainType.SOFTWARE,
        created_at=datetime.date(2026, 5, 24),
        freshness_date=datetime.date(2026, 5, 24),
    )
    assert meta.domain is DomainType.SOFTWARE


def test_review_schedule_initial_is_never_reviewed():
    schedule = ReviewSchedule.initial()
    assert schedule.stability is None
    assert schedule.difficulty is None
    assert schedule.due is None
    assert schedule.last_review is None
    assert schedule.state is None
    assert schedule.step is None


def test_review_schedule_is_new_when_never_reviewed():
    assert ReviewSchedule.initial().is_new() is True


def test_review_schedule_is_not_new_after_review():
    schedule = ReviewSchedule(
        stability=3.0,
        difficulty=5.0,
        due=datetime.datetime(2026, 5, 25, tzinfo=datetime.UTC),
        last_review=datetime.datetime(2026, 5, 24, tzinfo=datetime.UTC),
        state=2,
        step=0,
    )
    assert schedule.is_new() is False


def test_concept_state_composition():
    state = ConceptState(
        concept=Concept(
            course_slug="pytorch",
            key="tensors.creation",
            title="Creating tensors",
            order_index=1,
        ),
        status=MasteryStatus.NOT_STARTED,
        attempts=0,
        schedule=ReviewSchedule.initial(),
    )
    assert state.status is MasteryStatus.NOT_STARTED
    assert state.schedule.is_new() is True
