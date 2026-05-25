"""
Enumerations for Juku categorical values.
"""

from enum import Enum, IntEnum


class DomainType(str, Enum):
    """
    The kind of topic a course covers.
    """

    THEORY = "theory"
    SOFTWARE = "software"
    OTHER = "other"


class MasteryStatus(str, Enum):
    """
    Progress state of a concept.
    """

    NOT_STARTED = "not_started"
    LEARNING = "learning"
    MASTERED = "mastered"


class Rating(IntEnum):
    """
    A review outcome on the FSRS 4-level scale. Values match fsrs.Rating.
    """

    AGAIN = 1
    HARD = 2
    GOOD = 3
    EASY = 4

    @classmethod
    def from_result(cls, result: str) -> "Rating":
        """
        Parse a CLI-style rating string (again/hard/good/easy) into a Rating.
        """
        return cls[result.strip().upper()]

    def is_mastered(self) -> bool:
        """
        Return whether this rating counts as mastering the concept.

        Any rating except AGAIN means the rubric was satisfied.
        """
        return self is not Rating.AGAIN
