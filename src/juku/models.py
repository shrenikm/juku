"""
Frozen domain models for Juku state.
"""

import datetime

import attrs

from juku.constants import INITIAL_EASE_FACTOR
from juku.enums import DomainType, MasteryStatus


@attrs.frozen
class CourseMeta:
    """
    Metadata describing a registered course.
    """

    slug: str
    title: str
    domain: DomainType
    created_at: datetime.date
    freshness_date: datetime.date


@attrs.frozen
class Concept:
    """
    A single masterable, reviewable unit within a course.
    """

    course_slug: str
    key: str
    title: str
    order_index: int


@attrs.frozen
class ReviewSchedule:
    """
    SM-2 scheduling state for a concept.
    """

    repetitions: int
    ease_factor: float
    interval_days: int
    due_date: datetime.date | None

    @classmethod
    def initial(cls) -> "ReviewSchedule":
        """
        Return the schedule for a concept that has never been reviewed.
        """
        return cls(
            repetitions=0,
            ease_factor=INITIAL_EASE_FACTOR,
            interval_days=0,
            due_date=None,
        )


@attrs.frozen
class ConceptState:
    """
    The full dynamic state of a concept: mastery plus review schedule.
    """

    concept: Concept
    status: MasteryStatus
    attempts: int
    schedule: ReviewSchedule
    last_assessed: datetime.date | None
