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


def test_review_never_schedules_subday_interval():
    """
    Regression: py-fsrs's default sub-day learning steps (1m, 10m) parked freshly
    graded concepts in the Learning state, due again within minutes, so the day-scale
    spaced-review schedule never began. Every rating of a new concept must put the next
    review at least a day out.
    """
    one_day = datetime.timedelta(days=1)
    for rating in Rating:
        result = compute_next_review(ReviewSchedule.initial(), rating, NOW)
        assert result.due - NOW >= one_day, rating


def test_lapse_does_not_schedule_subday_relearning_step():
    """
    Regression: the default relearning step (10m) made a lapsed concept due within
    minutes. A failed review of a previously mastered concept must still schedule at
    least a day out.
    """
    matured = compute_next_review(ReviewSchedule.initial(), Rating.GOOD, NOW)
    later = NOW + datetime.timedelta(days=2)
    lapsed = compute_next_review(matured, Rating.AGAIN, later)
    assert lapsed.due - later >= datetime.timedelta(days=1)
