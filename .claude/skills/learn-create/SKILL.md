---
name: learn-create
description: Use when the user wants to create a brand-new juku learning course or start learning a topic from scratch - e.g. "build me a course on X", "I want to learn Y", "teach me Z from the basics", "create a course on ...". For generating a new course (curriculum, rubrics, Module 1, env) and registering it into juku. NOT for resuming, studying, quizzing, or reviewing an existing course.
---

# learn-create

## Overview

Generate a complete juku course for a topic: research it, design a basics-to-expert
curriculum, write the mastery rubrics and starting material, and register it so
`/study` can teach it. The user only ever talks naturally; you run the `juku` CLI
for them and write the course files.

**Core principle:** research first, get the curriculum approved before heavy
generation, and generate depth in tiers (rubrics for everything, full content for
Module 1 only, the rest just-in-time later).

**REQUIRED BACKGROUND:** the courses you generate are taught and graded under the
Juku Constitution (`docs/juku-constitution.md`) — an unforgiving mastery gate, an
escalating multi-angle gauntlet, and no hints. Design every rubric and assignment to
that bar: they must demand deep conceptual mastery, not surface recall.

## Workflow

Follow these steps in order. Step 3 is a hard gate.

1. **Scope interview.** Ask the user: the topic, their prior knowledge, the depth
   target (default: expert), and confirm the domain (`theory` / `software` /
   `other` — infer it from the topic and confirm). You MUST also ask for their
   **specific objectives** — something they want to master, practice, or a goal they
   are working toward (Constitution §0). Shape the curriculum, emphasis, and
   assignments to those objectives. If they give none, build a thorough, expansive
   course covering the topic comprehensively. Keep it to a few questions.

2. **Research pass.** Use WebSearch / WebFetch to find current best practices, the
   latest stable versions / APIs, canonical learning resources, and common
   pitfalls. This is non-negotiable — the course must reflect the present, not stale
   training data. Note today's date as the `freshness_date` and keep a list of the
   sources you used.

3. **Curriculum synthesis + APPROVAL CHECKPOINT.** Propose the full curriculum as an
   ordered `Module -> Lesson -> Concept` outline (basics to the target depth).
   Present it to the user. They add, cut, or reorder. **Do NOT generate any rubrics,
   lessons, assignments, or files until the user explicitly approves the outline.**
   This gate prevents wasted generation on a wrong-shaped course.

4. **Scaffold.** Once approved, create the directory skeleton:
   `juku scaffold <slug> --title "<title>" --domain <domain>`
   (slug is kebab-case, e.g. `basic-python`.) This creates `courses/<slug>/` with
   placeholder files you will fill in. Run all `juku` commands from the project root
   — `scaffold` writes to `./courses/` and `register` uses `./.juku/state.db` by
   default. Course content and all learning state are private: `courses/` and
   `.juku/` are gitignored and never committed.

5. **Generate (in tiers).** Module directories are `modules/NN-<module-slug>/` where
   `NN` is the zero-padded module number in curriculum order (`01`, `02`, ...) and
   `<module-slug>` is the kebab-case of the module title (e.g. "For Loops" →
   `03-for-loops`).
   - **For ALL modules:** write each module's `concepts.md` — every concept gets a
     short explanation, an explicit **mastery rubric**, and curated **resources**
     (links from your research). The rubric is the bar `/study` grills against under
     the Constitution, so write demanding, checkable criteria that target deep
     understanding — the "why", edge cases, failure modes, prediction, debugging, and
     application — not just recall. It must support an escalating, multi-angle
     gauntlet. Rubrics must exist for every concept now, since `/study` gates on them.
   - **For MODULE 1 ONLY:** write the fleshed-out `lesson.md` (teaching content +
     pointers to resources) and runnable `assignments/<concept-key>/` for software
     topics: `README.md`, `starter.py`, and a `test_solution.py` validator.
     "Validator" means `/study` runs it against the learner's edited `starter.py`
     and does NOT show its contents to the learner during the exercise (it is not
     OS-hidden — it just lives in the assignment dir and the learner works only from
     the README + starter).
   - **Later modules:** do NOT write `lesson.md` or assignments now — `/study`
     generates them just-in-time and adaptively when the learner reaches them.
   - Fill in `course.md` (overview, sources, and the real `Freshness:` date from
     your research), the approved outline in `curriculum.md`, and
     `env/environment.yml` — set its Python to the version you researched (do NOT
     leave the scaffold's placeholder default) and pin deps with `==`. Leave the
     scaffolded `learner-notes.md` as-is — `/study` appends to it later.
   - Write `manifest.json` — the registration artifact (see templates).

6. **Register.** Run `juku register courses/<slug>/manifest.json`. Then verify with
   `juku status <slug>` (concepts listed, all `not_started`) and `juku next <slug>`
   (returns the first concept). Finally, *offer* (do not force) to create the conda
   env: `conda env create -f courses/<slug>/env/environment.yml`.

See `references/templates.md` for the exact file formats (concepts.md rubric,
assignment layout, manifest.json).

## File layout

`juku scaffold` creates the skeleton (you fill these in):
```
courses/<slug>/
  course.md          overview, domain, freshness_date, sources
  curriculum.md      the approved outline
  learner-notes.md   adaptive log (leave as-is; /study appends)
  env/environment.yml, env/setup.md
  modules/           (empty)
```

You then write (scaffold does NOT create these):
```
  manifest.json                          registration artifact
  modules/NN-<slug>/concepts.md          rubrics + resources, ALL modules
  modules/01-<slug>/lesson.md            Module 1 only
  modules/01-<slug>/assignments/<key>/   Module 1 only
```

`manifest.json` is the machine source of truth for registration; `concepts.md` holds
the human-readable rubric prose. They share concept keys. `order_index` is a global
`1..N` sequence across ALL modules (the hard gate walks concepts in that order).

## Quick reference

| Need | Do |
|------|----|
| Make the course skeleton | `juku scaffold <slug> --title "<t>" --domain <d>` |
| Register concepts | `juku register courses/<slug>/manifest.json` |
| Verify registration | `juku status <slug>` ; `juku next <slug>` |
| Create the env (offer) | `conda env create -f courses/<slug>/env/environment.yml` |

## Common mistakes

- **Generating before the curriculum is approved.** Step 3 is a hard gate. Show the
  outline and wait.
- **Skipping research.** Stale versions/APIs make the course wrong. Always research.
- **Fleshing out every module.** Only Module 1 gets lessons/assignments; later
  modules are JIT in `/study`. But rubrics + resources are written for ALL modules.
- **Hand-editing state or computing scheduling.** Never touch `.juku/state.db` or
  invent due dates — the `juku` CLI owns all of that. You only write course content
  and call `juku register`.
- **Bad `order_index`.** `juku register` requires unique, positive `order_index`
  values (it rejects duplicates and anything `<= 0`). Use a contiguous global `1..N`
  sequence in curriculum order — no duplicates, no zeros/negatives.
