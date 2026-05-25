from juku.enums import DomainType, MasteryStatus, Rating


def test_domain_type_values():
    assert DomainType.THEORY.value == "theory"
    assert DomainType.SOFTWARE.value == "software"
    assert DomainType.OTHER.value == "other"


def test_mastery_status_values():
    assert MasteryStatus.NOT_STARTED.value == "not_started"
    assert MasteryStatus.LEARNING.value == "learning"
    assert MasteryStatus.MASTERED.value == "mastered"


def test_rating_values_match_fsrs():
    import fsrs

    assert Rating.AGAIN.value == fsrs.Rating.Again.value == 1
    assert Rating.HARD.value == fsrs.Rating.Hard.value == 2
    assert Rating.GOOD.value == fsrs.Rating.Good.value == 3
    assert Rating.EASY.value == fsrs.Rating.Easy.value == 4


def test_rating_from_result_string():
    assert Rating.from_result("again") is Rating.AGAIN
    assert Rating.from_result("good") is Rating.GOOD
    assert Rating.from_result("  EASY  ") is Rating.EASY


def test_rating_is_mastered():
    assert Rating.AGAIN.is_mastered() is False
    assert Rating.HARD.is_mastered() is True
    assert Rating.GOOD.is_mastered() is True
    assert Rating.EASY.is_mastered() is True
