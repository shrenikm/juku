"""
Frozen domain models for Juku state.
"""

import datetime

import attrs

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
    FSRS card state for a concept. All fields are None until the first review.
    """

    stability: float | None
    difficulty: float | None
    due: datetime.datetime | None
    last_review: datetime.datetime | None
    state: int | None
    step: int | None

    @classmethod
    def initial(cls) -> "ReviewSchedule":
        """
        Return the never-reviewed schedule (no FSRS card yet).
        """
        return cls(
            stability=None,
            difficulty=None,
            due=None,
            last_review=None,
            state=None,
            step=None,
        )

    def is_new(self) -> bool:
        """
        Return whether this concept has never been reviewed.
        """
        return self.last_review is None


@attrs.frozen
class ConceptState:
    """
    The full dynamic state of a concept: mastery plus FSRS schedule.
    """

    concept: Concept
    status: MasteryStatus
    attempts: int
    schedule: ReviewSchedule
