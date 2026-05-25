"""
Custom exception hierarchy for Juku.
"""


class JukuError(Exception):
    """
    Base class for all Juku errors.
    """


class CourseNotFoundError(JukuError):
    """
    Raised when a course slug is not present in the store.
    """


class ConceptNotFoundError(JukuError):
    """
    Raised when a concept key is not present for a course.
    """


class DuplicateCourseError(JukuError):
    """
    Raised when registering a course slug that already exists.
    """


class ManifestError(JukuError):
    """
    Raised when a course manifest is malformed.
    """
