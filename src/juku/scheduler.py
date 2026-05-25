"""
SM-2 spaced-repetition scheduling, implemented as pure functions.
"""

import datetime

from juku.constants import (
    FAIL_QUALITY,
    FIRST_INTERVAL_DAYS,
    MIN_EASE_FACTOR,
    PASS_QUALITY,
    QUALITY_PASS_THRESHOLD,
    SECOND_INTERVAL_DAYS,
)
from juku.enums import ReviewGrade
from juku.models import ReviewSchedule


def _updated_ease_factor(ease_factor: float, quality: int) -> float:
    """
    Apply the SM-2 ease-factor update, clamped at the minimum.
    """
    # Standard SM-2 ease-factor delta; quality is on the 0-5 SM-2 scale.
    delta = 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
    return max(MIN_EASE_FACTOR, ease_factor + delta)


def compute_next_review(
    current: ReviewSchedule, grade: ReviewGrade, today: datetime.date
) -> ReviewSchedule:
    """
    Return the schedule after grading a concept on the given day.
    """
    # Map the binary pass/fail outcome onto the SM-2 0-5 quality scale.
    quality = PASS_QUALITY if grade is ReviewGrade.PASS else FAIL_QUALITY
    ease_factor = _updated_ease_factor(current.ease_factor, quality)

    if quality < QUALITY_PASS_THRESHOLD:
        repetitions = 0
        interval_days = FIRST_INTERVAL_DAYS
    else:
        if current.repetitions == 0:
            interval_days = FIRST_INTERVAL_DAYS
        elif current.repetitions == 1:
            interval_days = SECOND_INTERVAL_DAYS
        else:
            # SM-2 computes the interval from the ease factor as it was before
            # this review, so use current.ease_factor rather than the updated value.
            interval_days = round(current.interval_days * current.ease_factor)
        repetitions = current.repetitions + 1

    due_date = today + datetime.timedelta(days=interval_days)
    return ReviewSchedule(
        repetitions=repetitions,
        ease_factor=ease_factor,
        interval_days=interval_days,
        due_date=due_date,
    )
