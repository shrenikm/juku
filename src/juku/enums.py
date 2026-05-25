"""
Enumerations for Juku categorical values.
"""

from enum import Enum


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


class ReviewGrade(str, Enum):
    """
    Outcome of a grilling or review for a concept.
    """

    PASS = "pass"
    FAIL = "fail"

    @classmethod
    def from_result(cls, result: str) -> "ReviewGrade":
        """
        Parse a CLI-style result string into a grade.
        """
        return cls(result.strip().lower())
