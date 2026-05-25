# Juku — `learn-create` Skill (Slice 2): Design

Date: 2026-05-24
Status: Approved (design); pending implementation planning

## Purpose

`learn-create` is the course-generation skill for Juku. Given a topic the user
chooses, it researches the subject, designs a curriculum from basics to expert,
generates the gate criteria and starting material, and registers the course's
concepts into the Slice 1 state store so `/study` (Slice 3) can teach it.

The user invokes this in natural language ("build me a course on X", "I want to
learn Y"); Claude detects intent and runs the skill. The user never types the
`juku` CLI directly.

This builds on Slice 1 (the `juku` package spine) plus the FSRS engine slice,
both merged: the package owns the data model, SQLite store, FSRS scheduler, and
CLI, including `juku register <manifest.json>`.

## Scope of this slice

Build the `learn-create` skill plus small supporting package additions, and
validate it by generating one real course end-to-end: **Basic Python** (lists,
tuples, loops, standard library, etc.). Basic Python is a software topic, so the
run exercises the conda-env and runnable-assignment paths, while being small and
stable enough to validate the machinery rather than deep research. The skill
itself is built to take any topic basics-to-expert; the pilot is deliberately
contained.

Out of scope: the `/study` teaching loop and just-in-time lesson generation
(Slice 3).

## Generation depth: skeleton, Module 1, and adaptive JIT

The course is generated in three tiers:

- **Upfront for ALL modules:** the curriculum map (module -> lesson -> concept),
  each concept's **mastery rubric** (the hard-gate criteria), and curated
  external resources. Rubrics must exist before `/study` can ever gate a
  concept; they are concise and stable, so all of them are generated now.
- **Upfront for Module 1 only:** detailed teaching content (`lesson.md`) and
  runnable assignments with validators.
- **Deferred to `/study` (Slice 3), generated just-in-time and adaptively:**
  later modules' lessons and assignments, produced when the learner reaches
  them, informed by `learner-notes.md` (qualitative struggles/misconceptions)
  and the structured signals already in the store (attempt counts and the
  scheduler's difficulty/stability state). Later content adapts to how the
  learner is actually doing. (The spaced-repetition scheduler is being switched
  from SM-2 to FSRS in a separate engine slice; `learn-create` does not depend
  on the scheduler, so this slice is unaffected.)

## Adaptive signal: `learner-notes.md`

Qualitative adaptive signal lives in a per-course human-readable markdown file,
`courses/<slug>/learner-notes.md`. `learn-create` seeds it; `/study` appends to
it after sessions (misconceptions hit, what clicked, recurring weak spots). JIT
generation reads it. This keeps the signal inspectable and git-diffable and
requires no change to the Slice 1 SQLite schema.

## The skill workflow

1. **Scope interview.** A few questions: topic, prior knowledge, depth target
   (default expert; for the pilot, solid fundamentals), and theory vs software
   vs mixed (auto-detected from the topic, confirmed with the user).
2. **Research pass.** Real WebSearch/WebFetch for current best practices, latest
   versions and APIs, canonical resources, and common pitfalls. Records a
   `freshness_date` (today) and a sources list in `course.md`.
3. **Curriculum synthesis with approval checkpoint.** The skill presents the
   proposed module -> lesson -> concept outline. The user adds, cuts, or
   reorders. No heavy generation happens until the user approves. This is the
   single control gate.
4. **Generation (on approval).** Generates: per-concept rubrics + curated
   resources for all modules; fully fleshed-out Module 1 (lessons + runnable
   assignments); the conda `environment.yml`; a seeded `learner-notes.md`; and
   `manifest.json`.
5. **Register.** Runs `juku register manifest.json`, then optionally creates the
   conda env (offered, not forced).

## Course file layout

```
courses/<slug>/
├── course.md            # overview, domain, freshness_date, sources, goal/scope
├── curriculum.md        # the approved human-readable outline
├── learner-notes.md     # adaptive signal log (seeded; /study appends)
├── manifest.json        # registration artifact (Slice 1 contract)
├── env/
│   ├── environment.yml  # conda env, pinned (software topics)
│   └── setup.md         # extra setup notes
└── modules/
    ├── 01-<module-slug>/
    │   ├── lesson.md        # FLESHED OUT for Module 1
    │   ├── concepts.md      # concepts with rubrics + curated resources
    │   └── assignments/
    │       └── <concept-key>/
    │           ├── README.md          # task description
    │           ├── starter.py         # starter code (software)
    │           └── test_solution.py   # hidden validator tests
    └── 02-<module-slug>/
        └── concepts.md      # rubrics + resources only; lesson.md + assignments JIT later
```

`manifest.json` is the machine source-of-truth for registration; `concepts.md`
holds the rubric prose for human reading. They share concept keys. Concept
`order_index` is a global sequence across all modules, since the Slice 1 hard
gate (`next_unmastered`) walks concepts in `order_index` order.

The manifest follows the Slice 1 contract exactly:

```json
{
  "slug": "basic-python",
  "title": "Basic Python",
  "domain": "software",
  "freshness_date": "2026-05-24",
  "concepts": [
    {"key": "fundamentals.variables", "title": "Variables and assignment", "order_index": 1}
  ]
}
```

## Package additions

Two small, in-spirit additions to the `juku` package (deterministic correctness
belongs in code, not the LLM):

1. **Stricter manifest validation in `juku register`.** Raise `ManifestError`
   on: empty concepts list, duplicate concept keys, duplicate or non-positive
   `order_index` values, and unknown `domain`. This prevents the skill from
   registering malformed state. Covered by unit tests.
2. **`juku scaffold <slug> --title <title> --domain <domain>`.** Creates the
   empty course directory skeleton (the directories and placeholder files in the
   layout above) so the skill does not hand-create directories. Covered by unit
   tests.

Everything else is skill instructions (`SKILL.md`) and content templates; no
other heavy code is added. The skill writes the content files and the manifest,
then calls the existing `juku register`.

## Environments

For software topics, `environment.yml` (conda, pinned with `==`) is generated at
create time. Actual `conda env create` is deferred: offered at the end of
`learn-create` and otherwise ensured by `/study` before running assignments.
Non-Python languages are handled ad hoc when reached, preserving the principle
of an isolated, reproducible environment per topic.

## Error handling

- Manifest validation errors surface as `ManifestError` (Slice 1 exception
  hierarchy) with a clear message; the CLI exits non-zero.
- If research sources are unavailable, the skill notes the gap in `course.md`
  rather than fabricating, and proceeds with model knowledge.
- The curriculum checkpoint prevents wasted generation on a wrong-shaped course.

## Testing and validation

- **Unit tests** for the package additions: stricter `register` validation
  (each rejection case) and `scaffold` (directory/file creation).
- **End-to-end validation run:** generate the `basic-python` course through the
  skill, run `juku register`, and confirm `juku status basic-python` lists the
  concepts and `juku next basic-python` returns the first one. This run is the
  integration test and produces the first usable (Module-1-ready) course. The
  generated `basic-python/` course is committed.

## Conventions

- Python additions: `attrs`, full type hints, conda env, deps pinned with `==`,
  Ruff formatting, pytest, the Slice 1 exception hierarchy and logger, per the
  user's standing Python style rules.
- Skill authored per the `superpowers:writing-skills` conventions.
