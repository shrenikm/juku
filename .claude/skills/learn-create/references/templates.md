# learn-create content templates

Concrete formats for the files the skill generates. Adapt the content; keep the
structure.

## `manifest.json` (registration artifact — must match the juku contract)

`order_index` is a global `1..N` sequence across every module, in curriculum order.
`domain` is one of `theory`, `software`, `other`. `freshness_date` is the research
date (ISO `YYYY-MM-DD`).

```json
{
  "slug": "basic-python",
  "title": "Basic Python",
  "domain": "software",
  "freshness_date": "2026-05-25",
  "concepts": [
    {"key": "fundamentals.variables", "title": "Variables and assignment", "order_index": 1},
    {"key": "fundamentals.lists", "title": "Lists and indexing", "order_index": 2},
    {"key": "fundamentals.loops", "title": "for and while loops", "order_index": 3}
  ]
}
```

Concept `key` convention: `<module-slug>.<concept-slug>`, unique within the course.

## `modules/NN-<module-slug>/concepts.md` (rubrics + resources — ALL modules)

One section per concept in the module. The mastery rubric is the hard gate `/study`
enforces, so make the criteria explicit and checkable.

```markdown
# Module 1: Fundamentals

## fundamentals.lists — Lists and indexing

Lists are ordered, mutable sequences. Covers creation, indexing, slicing,
mutation, and common methods.

### Mastery rubric
The learner has mastered this concept when they can, without hints:
- Explain when a list is the right choice vs a tuple, and why lists are mutable.
- Predict the output of non-trivial slicing (negative indices, steps).
- Mutate a list in place vs. produce a new list, and explain the difference.
- Identify and fix an off-by-one or aliasing bug in a small snippet.

### Resources
- [Python docs: Lists](https://docs.python.org/3/tutorial/datastructures.html)
- [Real Python: Lists and Tuples](https://realpython.com/python-lists-tuples/)
```

## `modules/01-<module-slug>/lesson.md` (Module 1 only)

Teaching content the learner reads, in your own words, pointing to the curated
resources. Cover each concept in the module, with worked examples. End with a short
recap. (Later modules' lessons are generated just-in-time by `/study`.)

## Software assignment — `modules/01-<module-slug>/assignments/<concept-key>/`

A runnable exercise with a validator. `/study` runs `test_solution.py` against the
learner's edited `starter.py` and does not reveal the validator's contents during the
exercise (it is not OS-hidden — the learner just works from the README + starter).

`README.md`:
```markdown
# Assignment: Lists and indexing

## Task
Implement `second_largest(values)` in `starter.py` so it returns the second-largest
distinct value in a list of ints, or `None` if there is no such value.

## Acceptance criteria
- Passes all checks in `test_solution.py`.
- Does not sort the whole list more than once.
```

`starter.py`:
```python
def second_largest(values: list[int]) -> int | None:
    """Return the second-largest distinct value, or None."""
    # TODO: implement
    raise NotImplementedError
```

`test_solution.py` (validator — pytest, not shown to the learner during the exercise):
```python
from starter import second_largest


def test_basic():
    assert second_largest([3, 1, 2]) == 2


def test_duplicates_are_distinct():
    assert second_largest([5, 5, 4]) == 4


def test_no_second():
    assert second_largest([7]) is None
    assert second_largest([7, 7]) is None
```

## Theory assignment (domain = theory)

No runnable code. Provide a problem set in `README.md` with a worked-solution rubric
the learner is graded against. Answers may be prose, ASCII math, or a photo of paper
work — the rubric describes the reasoning steps that must appear.

## `course.md` (fill in after research)

`juku scaffold` seeds this with a header (`# <title>`, `Domain:`, `Created:`) and
empty `## Overview` / `## Sources` sections. Keep the header, set the real
`freshness_date`, and fill the two sections:

```markdown
# Basic Python

Domain: software
Created: 2026-05-25
Freshness: 2026-05-25

## Overview

Scope and target depth: e.g. "Solid working fundamentals — lists, tuples, loops,
the standard library — up to writing small, idiomatic programs." Note the Python
version targeted.

## Sources

- [Python 3.13 tutorial](https://docs.python.org/3/tutorial/)
- [Real Python](https://realpython.com/)
(the links you actually used during research)
```
