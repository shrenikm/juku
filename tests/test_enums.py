from juku.enums import DomainType, MasteryStatus, ReviewGrade


def test_domain_type_values():
    assert DomainType.THEORY.value == "theory"
    assert DomainType.SOFTWARE.value == "software"
    assert DomainType.OTHER.value == "other"


def test_mastery_status_values():
    assert MasteryStatus.NOT_STARTED.value == "not_started"
    assert MasteryStatus.LEARNING.value == "learning"
    assert MasteryStatus.MASTERED.value == "mastered"


def test_review_grade_from_result_string():
    assert ReviewGrade.from_result("pass") is ReviewGrade.PASS
    assert ReviewGrade.from_result("fail") is ReviewGrade.FAIL


def test_review_grade_from_result_normalizes_whitespace_and_case():
    assert ReviewGrade.from_result("  PASS  ") is ReviewGrade.PASS
    assert ReviewGrade.from_result("Fail") is ReviewGrade.FAIL
