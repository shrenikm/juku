from juku.exceptions import (
    ConceptNotFoundError,
    CourseNotFoundError,
    DuplicateCourseError,
    JukuError,
    ManifestError,
)


def test_all_errors_inherit_from_base():
    for error_cls in (
        CourseNotFoundError,
        ConceptNotFoundError,
        DuplicateCourseError,
        ManifestError,
    ):
        assert issubclass(error_cls, JukuError)
