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
    {"key": "fundamentals.variables", "title": "Variables and assignment", "order_index": 1, "prerequisites": []},
    {"key": "fundamentals.lists", "title": "Lists and indexing", "order_index": 2, "prerequisites": ["fundamentals.variables"]},
    {"key": "fundamentals.loops", "title": "for and while loops", "order_index": 3, "prerequisites": ["fundamentals.lists"]}
  ]
}
```

Concept `key` convention: `<module-slug>.<concept-slug>`, unique within the course.
`prerequisites` references concept keys in the same course; the graph must be acyclic
(no self-loops, no cycles). Keep `order_index` topologically consistent — prerequisites
always come earlier (lower `order_index`) than the concepts that depend on them. Root
concepts with no dependencies use `[]`.

## `modules/NN-<module-slug>/concepts.md` (rubrics + resources — ALL modules)

One section per concept in the module. The mastery rubric is the hard gate the study
playbook enforces, so make the criteria explicit and checkable.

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

### Resources (VERIFIED only — §9)
Only links you fetched and read this session. Never cite from memory.
- [Python docs: Data Structures](https://docs.python.org/3/tutorial/datastructures.html)
- [Real Python: Lists and Tuples](https://realpython.com/python-lists-tuples/)
```

## Learner-facing material is HTML (§8)

`index.html`, `lesson.html`, and assignment `README.html` are self-contained,
well-formatted HTML the learner opens in a browser. Inline the CSS so each file
stands alone, put code in `<pre><code>`, render diagrams as inline `<svg>`, and link
the verified references with real `<a href>`.

## `index.html` (course landing page)

A self-contained page: course title, the Overview, and a list of links to each
module's `lesson.html`. The learner's entry point.

## `modules/01-<module-slug>/lesson.html` (Module 1 only)

Teaching content the learner reads — your own words, worked examples, diagrams, and
the verified references. It must be **self-contained (§11)**: every term, symbol, or
API the lesson uses is either defined where it appears or linked to a verified
reference the learner can follow — nothing is mentioned and left unexplained with no
way to look it up. Skeleton:

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Lists and indexing</title>
<style>
  body { max-width: 760px; margin: 2rem auto; padding: 0 1rem;
         font: 16px/1.6 system-ui, sans-serif; }
  pre { background: #f5f5f5; padding: 1rem; overflow-x: auto; border-radius: 6px; }
  code { font-family: ui-monospace, monospace; }
  figure { margin: 1.5rem 0; } .refs a { display: block; }
</style>
</head>
<body>
  <h1>Lists and indexing</h1>
  <p>Explain the concept in your own words, building intuition.</p>
  <h2>Worked example</h2>
  <pre><code>nums = [10, 20, 30]
print(nums[-1])  # 30</code></pre>
  <figure>
    <svg width="320" height="60" role="img" aria-label="Index positions diagram">
      <!-- inline SVG diagram -->
    </svg>
    <figcaption>Negative indices count from the end.</figcaption>
  </figure>
  <h2>References (verified)</h2>
  <p class="refs">
    <a href="https://docs.python.org/3/tutorial/datastructures.html">Python tutorial: Data Structures</a>
  </p>
</body>
</html>
```

(Later modules' `lesson.html` files are generated just-in-time by the study playbook.)

## Software assignment — `modules/01-<module-slug>/assignments/<concept-key>/`

A runnable exercise with a validator. The study playbook runs `test_solution.py`
against the learner's edited `starter.py` and does not reveal the validator's contents
during the exercise (not OS-hidden — the learner works from `README.html` +
`starter.py`).

`README.html` (the task prompt, as HTML):
```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Assignment: Lists and indexing</title></head>
<body>
  <h1>Assignment: Lists and indexing</h1>
  <h2>Task</h2>
  <p>Implement <code>second_largest(values)</code> in <code>starter.py</code> so it
  returns the second-largest <em>distinct</em> value in a list of ints, or
  <code>None</code> if there is no such value.</p>
  <h2>Acceptance criteria</h2>
  <ul>
    <li>Passes all checks in <code>test_solution.py</code>.</li>
    <li>Does not sort the whole list more than once.</li>
  </ul>
</body>
</html>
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

`check.json` (language-agnostic validation spec — the study playbook reads this to
know how to validate the assignment):
```json
{
  "language": "python",
  "env": "conda:juku-basic-python",
  "check": "python -m pytest -q test_solution.py",
  "cleanup": []
}
```

Fields:
- `language` — informational label; does not control execution.
- `env` — the isolated environment in which `check` is run. Use `conda:<name>` for
  Python environments, a build-dir scheme for compiled languages (e.g. a temp
  directory seeded from the assignment dir), or `none` when the language toolchain
  needs no special environment setup.
- `check` — the language-appropriate command run inside the assignment directory; exit
  code 0 means the assignment passes, any non-zero code means failure.
- `cleanup` — list of transient artifacts to delete after each run (e.g. `"build/"`
  for compiled outputs). Leave `[]` when nothing needs cleaning.

Non-Python example (Rust — `env` is `none` because `cargo` manages its own toolchain):
```json
{"language": "rust", "env": "none", "check": "cargo test", "cleanup": ["target/"]}
```

The study playbook reads `check.json`, runs the `check` command in the declared `env`,
and never reveals the file contents or the test validator to the learner.

## Theory assignment (domain = theory)

No runnable code. Provide a problem set in `README.html` with a worked-solution
rubric the learner is graded against. Answers may be prose, ASCII math, or a photo of
paper work — the rubric describes the reasoning steps that must appear.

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
