"""
FSRS spaced-repetition scheduling, implemented as a pure wrapper over py-fsrs.
"""

import datetime

from fsrs import Card, Scheduler, State
from fsrs import Rating as FsrsRating

from juku.constants import (
    DESIRED_RETENTION,
    ENABLE_FUZZING,
    LEARNING_STEPS,
    RELEARNING_STEPS,
)
from juku.enums import Rating
from juku.models import ReviewSchedule

# A single module-level scheduler. Fuzzing is disabled so scheduling is deterministic
# and therefore testable. Learning/relearning steps are empty so a graded review moves
# straight onto the day-scale schedule instead of py-fsrs's minute-scale steps (see
# constants).
_SCHEDULER = Scheduler(
    desired_retention=DESIRED_RETENTION,
    enable_fuzzing=ENABLE_FUZZING,
    learning_steps=LEARNING_STEPS,
    relearning_steps=RELEARNING_STEPS,
)


def _to_card(schedule: ReviewSchedule) -> Card:
    """
    Build an fsrs.Card from our stored schedule, or a fresh card if new.
    """
    if schedule.is_new():
        return Card()
    return Card(
        state=State(schedule.state),
        step=schedule.step,
        stability=schedule.stability,
        difficulty=schedule.difficulty,
        due=schedule.due,
        last_review=schedule.last_review,
    )


def _from_card(card: Card) -> ReviewSchedule:
    """
    Map an fsrs.Card back into our frozen ReviewSchedule.
    """
    return ReviewSchedule(
        stability=card.stability,
        difficulty=card.difficulty,
        due=card.due,
        last_review=card.last_review,
        state=int(card.state),
        step=card.step,
    )


def compute_next_review(
    current: ReviewSchedule, rating: Rating, now: datetime.datetime
) -> ReviewSchedule:
    """
    Return the FSRS schedule after reviewing a concept at the given UTC time.

    `now` must be timezone-aware UTC. `current` is not mutated.
    """
    card = _to_card(current)
    new_card, _ = _SCHEDULER.review_card(
        card, FsrsRating(int(rating)), review_datetime=now
    )
    return _from_card(new_card)
