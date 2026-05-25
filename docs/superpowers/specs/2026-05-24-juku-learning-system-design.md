# Juku — Accelerated Learning System: Design

Date: 2026-05-24
Status: Approved (design); pending implementation planning

## Purpose

Juku ("cram school") is a personal accelerated-learning system. For any topic
the user chooses (math, PyTorch, a programming language, etc.), the system
researches the subject, builds a detailed course from absolute basics to expert
level, then acts as an unforgiving professor: teaching, drilling, and refusing
to advance until each concept is genuinely mastered. It tracks long-term
retention with spaced repetition across all courses.

The single overriding objective is learning and understanding. Length and time
to completion are not constraints.

### Design objectives

1. Accelerated mastery — get as good as possible, as fast as possible.
2. Conceptual understanding first — the user is grilled hard; the course is
   unforgiving and does not move on from a concept until it is digested.
3. Reinforcement at two timescales:
   - Intra-session varied retrieval: even simple concepts are revisited
     repeatedly within a single session in different formats.
   - Inter-session spaced repetition: SM-2 scheduling across days and courses.
4. Learning is the only goal — no other product concerns.
5. Topics may be theoretical (math), software (languages, frameworks), or
   other. Theory answers are accepted in any modality (prose, ASCII math,
   photographs of paper work, voice-transcribed text).

## User experience principle

The user only ever talks to Claude in natural language, as if to a professor.
Claude detects intent and invokes the appropriate skill. The user never needs
to type a slash command (though they may) and never sees or runs the `juku`
CLI. The CLI is internal plumbing Claude runs to keep state correct.

## High-level architecture

Three deliverables working together:

- **`juku` Python package** — owns all deterministic, reliable bookkeeping:
  the data model, persistence, SM-2 scheduling math, and a CLI. This exists
  because LLMs are unreliable at exactly this work (date arithmetic, never
  losing state).
- **`learn-create` skill** — heavy, infrequent. Researches a topic and
  generates a complete course (content), then registers its concepts into the
  state store.
- **`study` skill** — the daily driver. Asks the package what the state of the
  world is, then teaches, grills, gates, and runs due reviews.

Separation of concerns: **content** (curriculum, lessons, rubrics, assignments)
lives as human-readable markdown, generated once and editable by hand.
**Dynamic state** (mastery, SM-2 schedules, attempt history) is owned
exclusively by the package and never hand-edited by Claude.

## Data model

The atomic unit is the **Concept**. A course decomposes as:

```
Course → Module → Lesson → Concept
```

- **Course** — a topic. Metadata: title, domain type (theory | software |
  other), creation date, research freshness date.
- **Module** — a major ordered section (basics → ... → expert).
- **Lesson** — teaching content + activities within a module.
- **Concept** — the masterable/reviewable unit. Each concept carries:
  - a **mastery rubric** (explicit gate criteria), and
  - an **SM-2 schedule** (ease factor, interval, repetitions, due date).
- **Assignment / Exercise** — practical work attached to lessons/concepts.
  Software: runnable starter + hidden validator/tests. Theory: problem set
  with worked-solution rubric.
- **MasteryRecord** — per concept: status (not-started | learning | mastered),
  attempt history, last assessed.

Lessons teach concepts; assignments exercise them; grilling assesses them;
SM-2 resurfaces them. Everything hangs off the Concept.

Models are implemented as frozen `attrs` classes.

## Repository layout

```
juku/
├── src/juku/              # Python package (state + bookkeeping only)
│   ├── models.py          # frozen attrs: Course, Module, Lesson, Concept, ...
│   ├── scheduler.py       # SM-2 logic
│   ├── store.py           # persistence (SQLite)
│   ├── cli.py             # juku due / grade / status / next / reset / register
│   └── ...
├── tests/
├── courses/               # the growing collection of topics (content)
│   ├── pytorch/
│   │   ├── course.md          # overview, domain type, research freshness date
│   │   ├── curriculum.md      # full module → lesson → concept map
│   │   ├── modules/
│   │   │   └── 01-tensors/
│   │   │       ├── lesson.md       # teaching content + curated resources
│   │   │       ├── concepts.md     # concepts + mastery rubrics
│   │   │       └── assignments/    # runnable code + hidden validators
│   │   └── env/               # conda environment.yml + setup notes
│   └── linear-algebra/...
├── .juku/state.db         # all dynamic state (committed to git)
└── pyproject.toml
```

## State storage decisions

- **Single SQLite database** at `.juku/state.db` across all courses. Chosen for
  clean cross-course "what is due today" queries and data integrity. Accessed
  only through the package.
- **State is committed to git.** Progress is versioned and portable across
  machines; learning history travels with the repo. A reset is therefore just
  another committed change, recoverable via git history.

## Reset / rewind

The package supports clearing state at three scopes:

- whole system,
- a single course,
- **from a specific concept** — wipes mastery + SM-2 schedules from that
  concept forward, so the user redoes from there.

Skipping *forward* past unmastered concepts is not allowed — it would violate
the hard gate. Only resetting/clearing backward is permitted.

## The CLI (`juku ...`) — internal plumbing

| Command | Purpose |
|---|---|
| `juku due` | concepts due for review today, across all courses |
| `juku status [course]` | progress, mastery map, what is next |
| `juku grade <concept> --result pass\|fail` | record a grilling/assignment outcome; update SM-2 |
| `juku next [course]` | next unmastered concept, respecting the gate |
| `juku reset [--course X] [--from <concept>]` | scratch / rewind |
| `juku register <course>` | ingest a generated course's concepts into the DB |

The skills perform pedagogy (teaching, questioning, judging). The CLI performs
bookkeeping (state, dates, SM-2 math). Claude never computes SM-2 by hand or
edits state files directly.

## learn-create skill (course generation)

1. **Scope interview** — brief questions: prior knowledge, any focus area
   (depth target is always expert per objective 1), theory vs software vs mixed.
2. **Research pass** — web search for current best practices, latest
   versions/APIs, canonical resources, and common pitfalls. Records a
   **freshness date** in `course.md`. Non-negotiable per objective 2.
3. **Curriculum synthesis** — basics → expert as ordered
   Module → Lesson → Concept, each concept with an explicit mastery rubric and
   pointers to authoritative external resources.
4. **Assignment authoring** — software: runnable starter + hidden
   validator/tests Claude executes against solutions. Theory: problem sets with
   worked-solution rubrics.
5. **Environment setup** (software) — generate `environment.yml` (conda, pinned
   with `==`, latest mutually-compatible versions).
6. **Register** concepts into the DB via `juku register`.

## study skill (teaching, grilling, gating, recall)

On invocation, the skill consults the package (`juku due`, `juku status`,
`juku next`) and decides whether to run due reviews, resume the current lesson,
or start something new. The user may steer in natural language ("teach me
PyTorch", "quiz me on linear algebra", "pick up where we left off").

### Per-concept core loop (hard gate)

Does not exit until the rubric is satisfied:

1. **Teach** — explain and point to curated resources.
2. **Varied retrieval** — hit the same concept repeatedly in different formats
   within the session: explain-it-back → apply in a mini-problem → a curveball
   from another angle → a delayed re-touch after intervening material →
   cross-link to earlier concepts. Applies even to "simple" concepts.
3. **Grill** — Socratic questions of escalating difficulty, ending extremely
   hard. Answers accepted in any modality (prose, ASCII math, photo, code).
4. **Assess against the rubric** — Claude grades explicitly. Pass →
   `juku grade pass` (concept enters SM-2). Fail → re-teach from a *different*
   angle, then re-test. No advancing.
5. Software assignments are run and validated by executing the hidden tests.

### Recall (SM-2 across sessions)

Every passed concept enters SM-2. A `study` session opens by running
`juku due`; anything due is quizzed first (varied formats again), and the
result feeds back into the schedule via `juku grade`. Failed reviews demote the
concept and may re-open teaching. Retention is the backbone, not an
afterthought.

## Software environments

Per topic: a conda environment defined in
`courses/<topic>/env/environment.yml`, pinned with `==` at latest
mutually-compatible versions. `learn-create` generates it; `study` ensures it
is active before running assignments. Non-Python languages are handled ad hoc
when reached, preserving the principle of an isolated, reproducible environment
per topic.

## Skill auto-invocation

For Claude to reliably trigger skills from natural language (without the user
typing slash commands), each skill needs a sharp trigger description covering
natural phrasings ("teach me X", "quiz me", "resume", "let's learn ...").

## Build order

The system is built in slices, each its own plan → implement cycle:

1. **Slice 1 — the spine:** `juku` package (models, SQLite store, SM-2
   scheduler, CLI) with tests. No skills yet. Provably-correct bookkeeping
   first.
2. **Slice 2 — `learn-create`:** course-generation skill, producing one real
   course end-to-end (a small pilot topic to validate the content format).
3. **Slice 3 — `study`:** the teaching/grilling/gating/recall loop wired to the
   CLI.
4. **Slice 4 — polish:** reset/rewind UX, multi-course `due` aggregation,
   environment automation.

This document covers the whole-system design. Implementation planning begins
with Slice 1.

## Conventions

- Python: `attrs` (frozen where possible), full type hints, conda env, deps
  pinned with `==`, Ruff formatting, pytest, custom logger and exception
  hierarchy, per the user's standing Python style rules.
