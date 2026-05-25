import datetime

from juku.constants import MIN_EASE_FACTOR
from juku.enums import ReviewGrade
from juku.models import ReviewSchedule
from juku.scheduler import compute_next_review

TODAY = datetime.date(2026, 5, 24)


def test_first_pass_sets_interval_one_day():
    result = compute_next_review(ReviewSchedule.initial(), ReviewGrade.PASS, TODAY)
    assert result.repetitions == 1
    assert result.interval_days == 1
    assert result.due_date == datetime.date(2026, 5, 25)
    # Quality 4 leaves the ease factor unchanged.
    assert result.ease_factor == 2.5


def test_second_pass_sets_interval_six_days():
    after_first = compute_next_review(ReviewSchedule.initial(), ReviewGrade.PASS, TODAY)
    after_second = compute_next_review(after_first, ReviewGrade.PASS, TODAY)
    assert after_second.repetitions == 2
    assert after_second.interval_days == 6
    assert after_second.due_date == datetime.date(2026, 5, 30)


def test_third_pass_multiplies_interval_by_ease_factor():
    schedule = ReviewSchedule.initial()
    for _ in range(3):
        schedule = compute_next_review(schedule, ReviewGrade.PASS, TODAY)
    # Third pass: interval = round(6 * 2.5) = 15.
    assert schedule.repetitions == 3
    assert schedule.interval_days == 15
    assert schedule.due_date == datetime.date(2026, 6, 8)


def test_fail_resets_repetitions_and_lowers_ease_factor():
    schedule = ReviewSchedule.initial()
    for _ in range(3):
        schedule = compute_next_review(schedule, ReviewGrade.PASS, TODAY)
    failed = compute_next_review(schedule, ReviewGrade.FAIL, TODAY)
    assert failed.repetitions == 0
    assert failed.interval_days == 1
    assert failed.due_date == datetime.date(2026, 5, 25)
    # Quality 2 lowers EF by 0.32.
    assert abs(failed.ease_factor - (2.5 - 0.32)) < 1e-9


def test_ease_factor_never_drops_below_minimum():
    schedule = ReviewSchedule.initial()
    for _ in range(20):
        schedule = compute_next_review(schedule, ReviewGrade.FAIL, TODAY)
    assert schedule.ease_factor == MIN_EASE_FACTOR


def test_fail_from_fresh_state():
    result = compute_next_review(ReviewSchedule.initial(), ReviewGrade.FAIL, TODAY)
    assert result.repetitions == 0
    assert result.interval_days == 1
    assert result.due_date == datetime.date(2026, 5, 25)


def test_pass_after_fail_restarts_interval():
    # A fail resets repetitions to 0, so the subsequent pass should behave as
    # if it were the very first pass and yield interval_days == 1.
    schedule = ReviewSchedule.initial()
    schedule = compute_next_review(schedule, ReviewGrade.FAIL, TODAY)
    schedule = compute_next_review(schedule, ReviewGrade.PASS, TODAY)
    assert schedule.repetitions == 1
    assert schedule.interval_days == 1
