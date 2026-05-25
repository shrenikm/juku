# Juku — FSRS Scheduler Engine Swap: Design

Date: 2026-05-24
Status: Approved (design); pending implementation planning

## Purpose

Replace the SM-2 spaced-repetition scheduler built in Slice 1 with FSRS (Free
Spaced Repetition Scheduler), using the official `py-fsrs` library. FSRS is more
accurate than SM-2 (it is the modern Anki default) and models memory with
per-concept stability and difficulty plus a 4-level rating.

This is a focused engine swap. It is independent of `learn-create` (which does
not touch the scheduler) and is sequenced before Slice 3 (`/study`), the only
consumer of scheduling. It deliberately changes the CLI and store contracts from
Slice 1; this is safe because no consumer of those contracts exists yet (the
skills are not built). There is no committed `state.db`, so there is no data
migration.

## Key decisions (from brainstorming)

- Use the `py-fsrs` library (pinned with `==`), not a hand-rolled FSRS.
- Adopt FSRS's 4-level rating; replace the binary `ReviewGrade`.
- Store FSRS card state as a frozen typed model and typed SQLite columns (not an
  opaque JSON blob), matching the Slice 1 style.
- Time is datetime/UTC throughout (FSRS is timezone-aware); `due`/`last_review`
  are stored as ISO-8601 UTC strings.
- Desired retention defaults to 0.9.

## The two mechanisms remain independent

Curriculum progression is governed by the hard mastery gate (`status` +
`next_unmastered`), which is unchanged. FSRS governs only the background review
queue (`due_concepts`). Mastering a concept's rubric advances the learner
immediately; FSRS reviews resurface later, interleaved, and never block forward
progress. A failed review (`Again`) demotes that one concept for re-teaching.

## Ratings and the gate

Replace `ReviewGrade(PASS, FAIL)` with `Rating`, mirroring FSRS:

```
AGAIN = 1
HARD  = 2
GOOD  = 3
EASY  = 4
```

`Rating` is an `IntEnum` whose values match `fsrs.Rating`. It includes a string
parser for the CLI (`again`/`hard`/`good`/`easy`).

Gate mapping in `grade()`:

- `AGAIN` -> mastery status `learning` (not mastered; re-teach/redo).
- `HARD`, `GOOD`, `EASY` -> mastery status `mastered`, with the rating fed to
  FSRS so harder passes get shorter intervals.

So the binary curriculum gate and the 4-level scheduling rating coexist: the
FSRS rating drives scheduling; whether it is `AGAIN` drives the gate.

## Model: ReviewSchedule as FSRS card state

`ReviewSchedule` is redefined as a frozen attrs model holding the FSRS card
fields we persist:

```
stability:   float | None       # None until first review
difficulty:  float | None        # None until first review
due:         datetime | None     # tz-aware UTC; None for a never-reviewed concept
last_review: datetime | None     # tz-aware UTC; None until first review
state:       int | None          # FSRS State value; None = never reviewed
step:        int | None          # FSRS learning step; None = never reviewed
```

`ReviewSchedule.initial()` returns the never-reviewed state (all fields `None`).
A concept that has never been graded has no FSRS card yet; `due` is `None`, so it
never appears in the review queue.

`ConceptState` continues to compose `Concept` + `status` (MasteryStatus) +
`attempts` + `schedule` (ReviewSchedule). Note `last_review` (FSRS) replaces the
Slice 1 `last_assessed` field.

## Scheduler: a pure wrapper over py-fsrs

`scheduler.py` exposes:

```python
def compute_next_review(
    current: ReviewSchedule, rating: Rating, now: datetime
) -> ReviewSchedule
```

Behavior:

- A module-level `fsrs.Scheduler(desired_retention=DESIRED_RETENTION)` is
  constructed once (deterministic given inputs).
- If `current` is the never-reviewed state (no card yet), start a fresh
  `fsrs.Card()`; otherwise reconstruct an `fsrs.Card` from `current`'s fields.
- Call `scheduler.review_card(card, fsrs_rating, review_datetime=now)` and map
  the returned card back into a new `ReviewSchedule`.
- `now` must be tz-aware UTC; the function does not mutate `current`.

The exact `py-fsrs` constructor/field names and the `review_card` signature must
be confirmed against the installed library version during implementation
(py-fsrs is timezone-aware and rejects naive datetimes).

`DESIRED_RETENTION = 0.9` lives in `constants.py`. The SM-2 constants
(`INITIAL_EASE_FACTOR`, `MIN_EASE_FACTOR`, `FIRST_INTERVAL_DAYS`,
`SECOND_INTERVAL_DAYS`, `PASS_QUALITY`, `FAIL_QUALITY`,
`QUALITY_PASS_THRESHOLD`) are removed. `DEFAULT_DB_PATH` stays.

## Store changes

`concept_state` schema: drop `repetitions`, `ease_factor`, `interval_days`,
`due_date`, `last_assessed`. Add (all nullable): `stability REAL`,
`difficulty REAL`, `due TEXT`, `last_review TEXT`, `fsrs_state INTEGER`,
`step INTEGER`. Keep `status` and `attempts`.

Method changes:

- `register_course`: initialize each concept's state to the never-reviewed
  schedule (all FSRS fields NULL), `status = not_started`, `attempts = 0`.
- `grade(course_slug, concept_key, rating: Rating, now: datetime) -> ConceptState`:
  load current schedule, call `compute_next_review`, persist the new FSRS fields,
  set `status = learning` if `rating is AGAIN` else `mastered`, increment
  `attempts`, set `last_review = now`. Return the reloaded state. Atomic
  (`with self._conn:`).
- `due_concepts(now: datetime) -> list[ConceptState]`: mastered concepts with
  `due IS NOT NULL AND due <= ?` (ISO-8601 UTC lexicographic compare), ordered by
  `due`, across all courses.
- `next_unmastered`: unchanged (status-based hard gate).
- `reset(...)`: reset to the never-reviewed schedule (all FSRS fields NULL) +
  `status = not_started`; the three scopes (system/course/from-concept) are
  unchanged.
- `_row_to_state` / `_parse_date`: updated to read the FSRS columns and parse ISO
  datetimes (tz-aware UTC).

## CLI changes

- `grade`: `--result pass|fail` becomes `--rating again|hard|good|easy`; parsed
  via `Rating`. Echoes `{concept}: {status}`.
- `due`: `--today` (date) becomes `--now` (optional ISO-8601 datetime, default
  `datetime.now(timezone.utc)`).
- `status`: prints the FSRS `due` datetime (or `-`) per concept.
- A `_parse_now(value: str | None) -> datetime` helper replaces `_parse_today`,
  returning a tz-aware UTC datetime.
- The uniform `(JukuError, ValueError)` error handling and `finally: store.close()`
  pattern from Slice 1 is preserved.

## Testing

Replace `test_scheduler.py` with behavioral FSRS tests that assert properties,
not library-specific magic numbers (which would couple tests to FSRS weights):

- A `GOOD` review of a fresh concept sets `due` strictly after `now`, and sets
  non-null `stability`/`difficulty`.
- Interval ordering for a fresh card: the next `due` for `EASY` >= `GOOD` >=
  `HARD`, and `AGAIN` yields the shortest next interval.
- A second `GOOD` review increases `stability` relative to the first.
- `AGAIN` after a mastered concept produces a short relapse interval and sets
  status to `learning`.
- A never-reviewed schedule grades without error (fresh-card path).

Update store tests (`grade`, `due`, `reset`, register/read round-trips) for the
new fields, ratings, and `now` semantics, including a cross-connection
persistence test of the FSRS fields. Update CLI tests for `--rating`/`--now` and
the error paths (invalid rating exits 1).

All tests run under the existing `juku` conda env via `conda run -n juku pytest`.

## Conventions

`attrs` frozen models, full type hints, deps pinned with `==`, Ruff formatting,
pytest, the Slice 1 exception hierarchy. `py-fsrs` added to `pyproject.toml`
dependencies at the latest compatible version, pinned.
