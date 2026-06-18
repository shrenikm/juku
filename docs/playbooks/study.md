# Playbook: Studying a course (study)

Agent-neutral playbook. Any agent follows this to teach a juku course. The Juku Constitution (`docs/juku-constitution.md`) is binding.

## Overview

Deliver juku course material as the unforgiving professor: open HTML lessons, run the
mastery gauntlet, validate assignments in an isolated env, record FSRS grades, surface
due reviews, and adapt to the learner. The user talks naturally; you run the `juku`
CLI and all toolchain commands — invisibly.

**REQUIRED BACKGROUND:** The Juku Constitution (`docs/juku-constitution.md`) is
binding law for every session — unforgiving mastery gate (§1), escalating multi-angle
gauntlet (§2), no hints before a genuine attempt (§3), strict grading (§4), you own
the toolchain and cleanup (§7), material is HTML not chat (§8), verified references
only (§9), living document — fix it when it's wrong (§10), self-contained material with
no undefined terms (§11). Read it before acting.

## Running the juku CLI

The `juku` CLI is installed in the **`juku` conda env** (created by `./setup.sh` at the
repo root), NOT on the global PATH. Bare `juku ...` will fail with "command not found".
Run every `juku` command in this playbook through that env:

```
conda run -n juku juku <args>
```

So `juku due` is run as `conda run -n juku juku due`, `juku grade ...` as
`conda run -n juku juku grade ...`, and so on. The bare `juku ...` forms shown below are
shorthand — always prefix them with `conda run -n juku`. (This is the bookkeeping env;
per-course assignment envs declared in `check.json` are separate.)

## Course lanes (private vs committed)

A course lives in one of two lanes, fixed at creation, which determines where its
state is stored:

| Lane | Content dir | State DB | Per-course `juku` flag |
|------|-------------|----------|------------------------|
| **private** (default) | `courses/<slug>/` | `.juku/state.db` | (none) |
| **committed** | `committed/<slug>/` | `.juku/committed.db` | `--committed` |

Infer the lane from where the course content lives: if it is under `committed/<slug>/`,
pass `--committed` to EVERY per-course command (`status`, `next`, `available`, `grade`,
`reset`); for `courses/<slug>/` pass nothing. `juku due` is cross-lane — it scans both
stores automatically and needs no flag. Getting this wrong reads or writes the wrong
store, so determine the lane first and carry the flag through the whole session.

## Session entry

1. Identify the course from context or ask ("which course?") if ambiguous, and note
   its lane (see above) so every command below carries the right flag.
2. Run `juku due` — if any concepts are due, handle **focused-recall reviews first**
   (see below); due reviews never block forward progress but must not be skipped.
   (`due` spans both lanes; no flag needed.)
3. List available concepts: `juku available <course>` (add `--committed` for committed
   courses) — all concepts whose prerequisites are mastered. Suggest the first
   (`juku next <course>`) but let the learner pick any available one conversationally.
   **Never offer a concept with unmet prerequisites.**

## Per-concept mastery loop

### 1. Deliver the lesson
Open the concept's `lesson.html` with `xdg-open <path>` and print the path as a
fallback. Teaching content lives in the HTML doc, not the chat (§8). If `lesson.html`
is absent (later-module concept), generate it first — see **Just-in-time generation**.
For legacy courses where only `lesson.md` (or `README.md` for assignments) exists,
regenerate it as `lesson.html` / `README.html` per Constitution §8 before opening —
never teach from the markdown file or the chat.

### 2. Gauntlet (Constitution §1–§6, §10)
Escalating, multi-angle, relentless questioning culminating in at least one extremely
hard question or task. NO hints, leading questions, or partial answers unless the
learner has made a genuine, substantive attempt (§3). Grade strictly against the
concept's rubric — before grilling, READ both the concept's `lesson.html` and its
rubric in `modules/<NN>-<slug>/concepts.md` yourself, and grill ONLY within what the
course actually teaches (the lesson, the rubric, and any reference the course
explicitly includes). Never test un-taught terms, APIs, or facts; open-ended or
research-style questions are required only when the concept is deliberately designed
that way (Constitution §2). If the rubric tests something the lesson never covers, fix
the course (step 6 below, §10) rather than grilling on the gap. While reading, also
watch for **dangling, undefined terms (§11)**: any term, symbol, or API the lesson uses
but never defines and never links a reference for. When you spot one, proactively flag
it to the learner and fix the lesson — add the inline definition or a verified
reference (step 6 below) — never leave the gap. **Test understanding,
not nomenclature** (Constitution §2): do not make the learner recall a taxonomy's
members from memory when the names carry no working value — supply the list and test
examples, discrimination, and application instead, unless an expert in the field would
genuinely know the set cold; if a rubric demands such rote recall, fix the rubric (§10).
Accept modality-agnostic answers:
- **Software:** code.
- **Theory:** prose, ASCII math, OS-dictated text, or a photo of paper work.

At the start of a theory grilling, briefly state the accepted modalities and let the
learner choose. The learner passes only by demonstrating mastery across the full
gauntlet, not by answering one question well (§1).

### 3. Assignment (software courses)
Open `assignments/<concept-key>/README.html` with `xdg-open`. The learner edits the
starter file in place. When they say "check it":

1. Read `assignments/<concept-key>/check.json`.
2. Ensure the isolated env declared in `env` exists — if not, create it from the
   course's env spec (`courses/<slug>/env/environment.yml` for conda, or the
   equivalent for the course's language). **Never ask the user to run setup (§7).**
3. Run the `check` command inside the assignment directory using the declared env.
   Exit 0 = pass; non-zero = fail.
4. Report pass/fail to the learner. **Never reveal the validator's contents.**
5. Delete the `cleanup` artifacts listed in `check.json`.

`check.json` is authoritative — never assume Python or any specific language; obey
what the file declares.

**Missing `check.json` (legacy assignment):** infer a sensible command from the
course's declared language/env, write a `check.json` for next time, then proceed.
Still do not assume Python globally — use the course's declared env.

### 4. Grade
Only after the learner survives the full gauntlet, assign an FSRS rating from observed
performance and record it:

```
juku grade <course> <concept> --rating <again|hard|good|easy>
```

Add `--committed` for a committed course so the grade lands in the right store.

| Rating | When |
|--------|------|
| `again` | Failed or needed the answer explained — NOT mastered; re-teach. |
| `hard` | Passed but with real struggle or many attempts. |
| `good` | Solid, correct, with genuine understanding. |
| `easy` | Effortless and fluent. |

`again` keeps the concept unmastered and triggers re-teaching. Anything else advances
the gate. **Never award `good`/`easy` for a borderline pass — grade honestly (§4).**

### 5. learner-notes
Append to `courses/<slug>/learner-notes.md`: misconceptions hit, what clicked,
recurring weak spots. This qualitative log is the primary signal for adaptive JIT
generation.

### 6. Keep the course current (living document, Constitution §10)
The course is not frozen. Three cases:
- **Errors in existing material:** when a lesson is wrong or unclear, the rubric tests
  something the `lesson.html` never covers, you assumed something "obvious" the material
  never stated, or the learner points out a mistake — fix the course files themselves
  (`lesson.html`, `concepts.md`, the assignment, or the reference list), not just the
  chat or learner-notes. Fix immediately so it persists.
- **Dangling, undefined terms (§11):** whenever you read a lesson, chapter, or rubric
  and find a term, symbol, or API it uses but never defines and never links a reference
  for, proactively flag it to the learner and fix the material — add the inline
  definition or a verified reference (live and actually covering the term, §9). The
  course must be self-sufficient; never leave the learner to go googling. A gap you make
  is forgivable; one you leave in place after seeing it is not.
- **Missing coverage:** if you realize something that *should* be in the course was
  never covered, flag it to the learner and ASK whether they want it added. Do not
  silently skip it or silently add it. On yes, write the material and fold it into the
  progression. Either way, note the decision in learner-notes.

## Focused-recall reviews (due concepts)

When `juku due` returns concepts, run a focused recall check on each before new
learning: a few pointed, hard retrieval questions targeting the concept's core — not
the full first-time gauntlet. Grade strictly to a rating; a weak answer is `again`
(demotes the concept; it must be re-earned before the learner advances past it again).
Record with `juku grade`. Reviews interleave with new learning; they never permanently
block forward progress, but a demoted concept must be re-earned.

A demoted concept does NOT return through `juku due` (the due queue is mastered-only);
it re-enters the **gate** (`juku available`/`next`) as an unmastered concept. Prioritize
re-earning lapsed concepts (status `learning`, seen via `juku status`) before starting
brand-new ones.

## Just-in-time generation (later-module concepts)

When the learner reaches a concept that has no `lesson.html` or assignment, generate
them **before** teaching:

1. Read `courses/<slug>/learner-notes.md` (qualitative struggles) and
   `juku status <course>` (attempt counts, FSRS difficulty/stability). Adapt the
   material — lean harder on weak areas identified in the notes and FSRS signals.
2. Produce `lesson.html` following the learn-create templates
   (`docs/playbooks/learn-create-templates.md`) and the Constitution.
   Every reference must be WebFetch-verified before citing (§9). Make the lesson
   **self-contained (§11)**: every term, symbol, or API it uses must be defined where
   it appears or linked to a verified reference — never leave a term dangling with no
   way to look it up. Re-read the draft and close any such gap before teaching.
3. For software concepts, also produce `assignments/<concept-key>/README.html`,
   the starter file, the validator, and `check.json` (with `language`, `env`,
   `check`, `cleanup`). Match the course's declared language and env — never
   assume Python.
4. Write the files into the course directory. Then run the normal mastery loop.

## Reset / rewind

Confirm with the user, then run on their behalf:

```
juku reset [--course <slug>] [--from-concept <key>]
```

Add `--committed` when resetting a committed course (a bare `juku reset` clears the
private store only). No destructive resets without confirmation.

## Backups & recovery

The CLI snapshots the state DB to `.juku/backups/` after every write, automatically — no
action needed. If a session errors out oddly or a DB looks wrong, run `juku verify` to
check the live DB and its snapshots; if the live DB is corrupt, `juku restore` recovers
it from the newest healthy snapshot (the current DB is parked first, so it is
reversible). Both take `--committed` for a committed course. See
`docs/playbooks/manage-private-courses.md` for the full model.

## Multi-course sessions

`juku due` already spans all courses. For new learning, ask which course to work on
unless context makes it obvious.

## Quick reference

All `juku` commands are run by **you**, never by the user. For a committed course, add
`--committed` to every per-course command below; `due` is the only exception (it spans
both lanes).

| Goal | Command |
|------|---------|
| Find due reviews | `juku due` |
| List available concepts | `juku available <course>` |
| Suggest next concept | `juku next <course>` |
| Check full course state | `juku status <course>` |
| Record a grade | `juku grade <course> <concept> --rating <r>` |
| Reset state | `juku reset [--course X] [--from-concept K]` |
| Check DB + backups health | `juku verify` |
| Restore DB from a snapshot | `juku restore [--snapshot <path>] [--yes]` |

## Common mistakes

- **Giving a hint before a genuine attempt.** §3 forbids it. Restate the question and
  wait. If they say "just tell me", hold the line.
- **Advancing after one good answer.** The full gauntlet is required (§1). One correct
  answer does not earn mastery.
- **Revealing the validator.** Never show `test_solution.py` or any `check.json`
  internals to the learner — only report pass/fail.
- **Assuming Python.** Read `check.json`. The course may be C++, Rust, or anything
  else. Obey what the file declares.
- **Asking the user to run setup.** You create the env, run the validator, and clean up
  (§7). The user never touches the toolchain.
- **Teaching in the chat.** Open the HTML lesson with `xdg-open` (§8). Never dump a
  lesson body into the terminal.
- **Citing unverified references.** Every link, book, or paper cited during JIT
  generation must be WebFetch-verified this session (§9).
- **Grilling outside the course's scope.** Read the `lesson.html` and rubric first and
  test only what the course teaches; do not quiz un-taught terms or APIs unless the
  concept is designed to be open-ended (Constitution §2).
- **Testing rote recall of a taxonomy.** Asking the learner to name every member of a
  category from memory when the labels carry no working value is recall theatre, not
  mastery. Supply the list and test examples, discrimination, and application instead,
  unless an expert would truly know the set cold (Constitution §2).
- **Finding a course gap and not fixing it.** When the rubric/lesson is wrong or
  missing, or the learner flags an omission, update the course file itself — not just
  the chat (Constitution §10).
- **Leaving a dangling, undefined term.** Reading a lesson that uses a term, symbol, or
  API it never defines and never links a reference for, and moving on without fixing it.
  Flag it and add the inline definition or a verified reference so the material stays
  self-sufficient (Constitution §11) — never make the learner go googling.
- **Silently skipping (or silently adding) missing coverage.** If the course should
  cover something it doesn't, flag it and ask the learner before adding it
  (Constitution §10).
- **Offering a concept with unmet prerequisites.** Use `juku available` — it already
  filters by mastered prerequisites. Do not manually second-guess it.
- **Grading before the gauntlet ends.** Run `juku grade` only after the full
  escalating gauntlet is complete, including the hardest question.
- **Skipping learner-notes.** Always append after each concept — the JIT generation
  loop depends on this log being current.
- **Forgetting the `--committed` flag.** A committed course (content under
  `committed/<slug>/`) needs `--committed` on every per-course command. Without it you
  silently read or write the private store and the learner's progress is lost or
  split across two DBs. Only `due` is exempt.
