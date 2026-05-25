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


def test_review_schedule_defaults_for_new_concept():
    schedule = ReviewSchedule.initial()
    assert schedule.repetitions == 0
    assert schedule.ease_factor == 2.5
    assert schedule.interval_days == 0
    assert schedule.due_date is None


def test_concept_state_holds_status_and_schedule():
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
        last_assessed=None,
    )
    assert state.status is MasteryStatus.NOT_STARTED
    assert state.schedule.repetitions == 0
