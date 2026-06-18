"""
Custom exception hierarchy for Juku.
"""


class JukuError(Exception):
    """
    Base class for all Juku errors.
    """


class StoreNotFoundError(JukuError):
    """
    Raised when a read or update command targets a state DB that does not exist.

    Only registration creates a store; every other command requires one already on
    disk so a stray, empty DB is never written from the wrong directory.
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


class BackupError(JukuError):
    """
    Base class for backup and restore failures.
    """


class IntegrityCheckFailed(BackupError):
    """
    Raised when a SQLite PRAGMA integrity_check does not return 'ok'.
    """


class SnapshotNotFoundError(BackupError):
    """
    Raised when no usable snapshot exists to restore from.
    """
