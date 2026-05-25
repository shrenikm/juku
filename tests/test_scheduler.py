import datetime

from juku.enums import Rating
from juku.models import ReviewSchedule
from juku.scheduler import compute_next_review

NOW = datetime.datetime(2026, 5, 24, 12, 0, 0, tzinfo=datetime.UTC)


def test_good_review_of_new_concept_sets_future_due_and_memory():
    result = compute_next_review(ReviewSchedule.initial(), Rating.GOOD, NOW)
    assert result.due is not None and result.due > NOW
    assert result.stability is not None
    assert result.difficulty is not None
    assert result.last_review == NOW
    assert result.is_new() is False


def test_due_datetimes_are_timezone_aware_utc():
    result = compute_next_review(ReviewSchedule.initial(), Rating.GOOD, NOW)
    assert result.due.tzinfo is not None
    assert result.due.utcoffset() == datetime.timedelta(0)


def test_rating_ordering_again_is_soonest_easy_is_latest():
    again = compute_next_review(ReviewSchedule.initial(), Rating.AGAIN, NOW)
    good = compute_next_review(ReviewSchedule.initial(), Rating.GOOD, NOW)
    easy = compute_next_review(ReviewSchedule.initial(), Rating.EASY, NOW)
    assert again.due <= good.due <= easy.due


def test_repeated_good_reviews_increase_stability():
    first = compute_next_review(ReviewSchedule.initial(), Rating.GOOD, NOW)
    later = NOW + datetime.timedelta(days=10)
    second = compute_next_review(first, Rating.GOOD, later)
    assert second.stability > first.stability


def test_deterministic_no_fuzzing():
    a = compute_next_review(ReviewSchedule.initial(), Rating.EASY, NOW)
    b = compute_next_review(ReviewSchedule.initial(), Rating.EASY, NOW)
    assert a.due == b.due
    assert a.stability == b.stability


def test_does_not_mutate_input():
    initial = ReviewSchedule.initial()
    compute_next_review(initial, Rating.GOOD, NOW)
    assert initial.is_new() is True
    assert initial.due is None
