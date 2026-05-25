# Juku — `/study` Skill (Slice 3): Design

Date: 2026-05-25
Status: Approved (design); pending implementation planning

## Purpose

`/study` is the teaching skill — the unforgiving professor. It delivers a course's
material, runs the mastery gauntlet, validates assignments, records grades and FSRS
scheduling, surfaces due reviews, and adapts to the learner. It is governed entirely
by the Juku Constitution (`docs/juku-constitution.md`).

The user only ever talks naturally ("teach me X", "what's due?", "quiz me",
"let's continue"). The agent runs the `juku` CLI and all toolchain commands
invisibly. The user NEVER interacts with backend tooling, and NOTHING assumes a
particular language — Python is one case among many.

Builds on: the merged `juku` package (FSRS bookkeeping CLI: `register`/`grade`/
`due`/`next`/`status`/`reset`), the `learn-create` skill (course generation), and
the Constitution.

## Scope and decomposition

Built in phases on a single branch (`slice-3-study`); validated between phases;
merged only when the whole skill is done.

- **3a — Core mastery loop** for already-generated concepts: session entry, deliver
  HTML lesson, run the gauntlet, validate assignments in an isolated per-language
  env, grade via `juku`, focused-recall due reviews, update `learner-notes.md`.
- **3b — Adaptive JIT generation**: when the learner reaches a later-module concept
  with no `lesson.html`/assignment yet, generate it just-in-time — adapted to
  `learner-notes.md` and FSRS signals — reusing `learn-create`'s templates and the
  Constitution.
- **3c — Polish**: reset/rewind UX through `/study`, multi-course sessions,
  env/artifact-cleanup robustness.

## Language-agnostic assignment validation

NOTHING here is Python-specific. Each software assignment carries a small declared
validation spec, `check.json`, authored by `learn-create`/JIT-gen for that course's
language:

```json
{
  "language": "python",
  "env": "conda:juku-<slug>",
  "check": "python -m pytest -q test_solution.py",
  "cleanup": []
}
```

- `env` describes the isolated environment: `conda:<name>` (Python), or another
  scheme for other languages (e.g. a throwaway build dir for C++/Rust); `none` if no
  env is needed.
- `check` is the language-appropriate command run in the assignment directory; exit
  code 0 = pass.
- `cleanup` lists transient artifacts to delete after the run (e.g. `build/`,
  compiled binaries). The per-course isolated env itself persists and is reused; only
  transient build/compile output is removed each run.

`/study` (the agent, Constitution §7) ensures the env exists (creating it from the
course's env spec if needed — never asking the user), runs `check`, reports pass/fail
WITHOUT revealing the validator's contents, and cleans up. This makes the SAME loop
work for any language. As part of this branch, `learn-create`'s templates are updated
to emit `check.json` per assignment.

## Session flow (3a)

On invocation (or natural-language intent):

1. `juku due` → if any concepts are due, run **focused-recall reviews first** (see
   below), each ending in a `juku grade --rating`.
2. Then the learner continues: `juku next <course>` returns the lowest-order
   unmastered concept; enter its mastery loop. The user may steer to a specific
   course/concept or ask what's due.

Multi-course handling is light in 3a (operate on the course in context); fuller
cross-course orchestration is 3c.

## Per-concept mastery loop (3a)

1. **Deliver the lesson.** Open the concept's module `lesson.html` via `xdg-open`
   (and print the path as fallback). Teaching content is HTML (§8); the chat is for
   dialogue and grilling, never the lesson body.
2. **Gauntlet** (Constitution §1–§6): escalating, multi-angle, repeated questioning
   culminating in at least one extremely hard question/task; NO hints unless the
   learner has genuinely attempted; graded strictly against the concept's rubric
   (read from the module's `concepts.md`). Answers are modality-agnostic — software:
   code; theory: prose, ASCII math, OS-dictated text, or a photo of paper work. At
   the start of a theory grilling, briefly tell the learner the accepted answer
   modalities and let them choose. No new code is needed for any modality.
3. **Assignment** (software): open `README.html`; the learner edits `starter.py` (or
   the language's starter file) in place; on "check it", run the declared `check`
   command in the isolated env, report pass/fail (never the validator source), clean
   up transient artifacts.
4. **Grade.** Only after the learner survives the full gauntlet, the agent assigns an
   FSRS rating from observed performance and records it with
   `juku grade <course> <concept> --rating <again|hard|good|easy>`:
   - `again` — failed / needed the answer explained (not mastered; re-teach).
   - `hard` — passed but with real struggle or many attempts.
   - `good` — solid, correct, with understanding.
   - `easy` — effortless and fluent.
   Anything but `again` advances the gate; `again` keeps the concept unmastered.
5. **learner-notes.** Append to `courses/<slug>/learner-notes.md`: misconceptions
   hit, what clicked, recurring weak spots — the qualitative signal 3b adapts to.

## Focused-recall reviews (3a)

When a mastered concept is due (`juku due`), run a focused recall check — a few
pointed, hard retrieval questions targeting the concept's core, not the full
first-time gauntlet. Grade strictly to a rating: a weak answer is `again` (demotes to
`learning`, triggers re-teach); otherwise `hard`/`good`/`easy`. Record via
`juku grade`. Reviews interleave with new learning and never block forward progress
(except a demoted concept must be re-earned).

## Adaptive JIT generation (3b)

When `/study` reaches a concept lacking `lesson.html`/assignment (later modules),
generate them just-in-time before teaching: produce the HTML lesson and (software)
the assignment + `check.json`, following `learn-create`'s templates and the
Constitution, adapted using `learner-notes.md` (qualitative struggles) and the
store's structured signals (attempt counts, FSRS difficulty/stability). References
must still be WebFetch-verified (§9). The generated files are written into the course
dir (gitignored) and the loop proceeds as in 3a.

## Components

- **`.claude/skills/study/SKILL.md`** (+ `references/` as needed) — the skill: session
  flow, the mastery loop, focused-recall reviews, language-agnostic validation
  orchestration, grading guidance, learner-notes updates, and (3b) JIT generation.
- **`learn-create` template update** — emit `check.json` per software assignment so
  validation is declared and language-agnostic.
- No new `juku` package commands: validation/build/run is an agent+toolchain concern
  (§7), and the bookkeeping CLI stays language-agnostic and execution-free.

## Error handling

- Env setup or validation failure surfaces clearly; the agent never asks the user to
  run backend commands. Transient artifacts are cleaned even on failure.
- A missing `check.json` on a legacy assignment: the agent infers a sensible
  language-appropriate command from the course's env spec and writes a `check.json`
  for next time (still never assuming Python globally — it uses the course's declared
  language/env).
- `juku grade`/`due`/`next` errors surface via the CLI's existing non-zero exits.

## Testing and validation

- The `learn-create` `check.json` template addition is exercised by regenerating the
  pilot course's Module-1 assignments with a `check.json` and confirming the declared
  command runs in the isolated env.
- The `study` skill is validated by a cold-read application test and by running
  `/study` end-to-end against the existing Python pilot course
  (`python-lists-tuples-loops`): deliver a lesson, run a (short) gauntlet, validate an
  assignment via its declared command in the isolated conda env with cleanup, and
  record a grade through `juku`.
- Phase 3b is validated by reaching a Module-2 concept and confirming JIT generation
  produces a valid `lesson.html` + assignment + `check.json`.

## Conventions

Skill authored per `superpowers:writing-skills`. Any package/test changes follow the
standing Python style rules (attrs, type hints, Ruff, pytest, conda env). All
learner data stays private/gitignored (`courses/`, `.juku/`).
