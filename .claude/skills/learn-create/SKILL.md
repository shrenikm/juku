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

Three Constitution rules shape what you produce here:
- **§8 — material is HTML.** Teaching content (lessons, explanations, worked
  examples, diagrams) and assignment prompts are well-formatted, self-contained HTML
  files the learner opens in a browser — never markdown dumped into chat.
- **§9 — verified references only.** Every link/book/paper you cite must be fetched
  and read (WebFetch) this session before citing. Never cite from memory.
- **§7 — you own the toolchain.** For software courses you set up the isolated env,
  run/build/validate, and clean up — never the user.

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
   training data. Per Constitution §9, **VERIFY every reference by fetching and
   reading it (WebFetch) before you cite it** — never cite a URL from memory. For
   theory courses prefer books and arXiv papers / whitepapers. Note today's date as
   the `freshness_date` and keep the list of verified sources.

3. **Curriculum synthesis + APPROVAL CHECKPOINT.** Propose the full curriculum as an
   ordered `Module -> Lesson -> Concept` outline (basics to the target depth).
   Present it to the user. They add, cut, or reorder. **Do NOT generate any rubrics,
   lessons, assignments, or files until the user explicitly approves the outline.**
   This gate prevents wasted generation on a wrong-shaped course. The curriculum is a
   **prerequisite DAG**: each concept declares the concepts it directly builds on;
   keep `order_index` topologically consistent so every prerequisite appears earlier
   (lower `order_index`) than the concepts that depend on it.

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
     (only references you VERIFIED in Step 2, per §9). `concepts.md` is internal
     (agent-facing rubric prose, not shown to the learner), so markdown is fine. The
     rubric is the bar `/study` grills against under the Constitution, so write
     demanding, checkable criteria that target deep understanding — the "why", edge
     cases, failure modes, prediction, debugging, and application — not just recall.
     It must support an escalating, multi-angle gauntlet. Rubrics must exist for
     every concept now, since `/study` gates on them.
   - **For MODULE 1 ONLY:** write the learner-facing teaching content as
     **`lesson.html`** (§8): a self-contained, well-formatted HTML doc (inline CSS,
     semantic sections, code in `<pre><code>`, diagrams as inline SVG, and the
     verified references as real `<a href>` links). Plus runnable
     `assignments/<concept-key>/` for software topics: **`README.html`** (the task
     prompt + acceptance criteria, also HTML), `starter.py`, and a `test_solution.py`
     validator. "Validator" means `/study` runs it against the learner's edited
     `starter.py` and does NOT show its contents to the learner (not OS-hidden — it
     lives in the assignment dir; the learner works from the README + starter).
   - **Course landing page:** write `index.html` — a self-contained HTML page with
     the course overview and links to each module's `lesson.html`. This is the
     learner's entry point.
   - **Later modules:** do NOT write `lesson.html` or assignments now — `/study`
     generates them just-in-time and adaptively when the learner reaches them.
   - Fill in `course.md` (overview, sources, and the real `Freshness:` date from
     your research), the approved outline in `curriculum.md`, and
     `env/environment.yml` — set its Python to the version you researched (do NOT
     leave the scaffold's placeholder default) and pin deps with `==`. Leave the
     scaffolded `learner-notes.md` as-is — `/study` appends to it later.
   - Write `manifest.json` — the registration artifact (see templates). Include a
     `prerequisites` list for every concept: root concepts use `[]`; others list the
     keys of concepts they directly depend on. Prerequisites must reference existing
     keys in the same course and the graph must be acyclic with no self-loops.
   - For each software assignment, ALSO write a `check.json` next to `starter.py`
     and `test_solution.py` containing the language-agnostic validation spec
     (`language`, `env`, `check`, `cleanup`). `/study` uses this to run and grade
     the assignment — see templates for the exact format and a non-Python example.

6. **Register.** Run `juku register courses/<slug>/manifest.json`. Then verify with
   `juku status <slug>` (concepts listed, all `not_started`) and `juku next <slug>`
   (returns the first concept).

7. **Validate Module 1 assignments (you own the toolchain, §7).** For software
   courses, create the course's isolated conda env
   (`conda env create -f courses/<slug>/env/environment.yml`) yourself — never ask
   the user to. Confirm each Module 1 `test_solution.py` passes against a correct
   reference solution and fails against the starter, running everything inside that
   env. Restore the starter afterward and remove any temporary build/output
   artifacts. `/study` reuses this env later; the user never runs build/setup
   commands.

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
  manifest.json                              registration artifact
  index.html                                 course landing page (HTML)
  modules/NN-<slug>/concepts.md              rubrics + resources, ALL modules (internal md)
  modules/01-<slug>/lesson.html              Module 1 only (learner-facing HTML)
  modules/01-<slug>/assignments/<key>/       Module 1 only:
    README.html, starter.py, test_solution.py, check.json
```

`manifest.json` is the machine source of truth for registration; `concepts.md` holds
the internal (agent-facing) rubric prose. Learner-facing material — `index.html`,
`lesson.html`, assignment `README.html` — is well-formatted, self-contained HTML
(§8). They share concept keys. `order_index` is a global `1..N` sequence across ALL
modules (the hard gate walks concepts in that order).

## Quick reference

| Need | Do |
|------|----|
| Make the course skeleton | `juku scaffold <slug> --title "<t>" --domain <d>` |
| Register concepts | `juku register courses/<slug>/manifest.json` |
| Verify registration | `juku status <slug>` ; `juku next <slug>` |
| Create the env (you, not the user) | `conda env create -f courses/<slug>/env/environment.yml` |

## Common mistakes

- **Generating before the curriculum is approved.** Step 3 is a hard gate. Show the
  outline and wait.
- **Skipping research.** Stale versions/APIs make the course wrong. Always research.
- **Fleshing out every module.** Only Module 1 gets lessons/assignments; later
  modules are JIT in `/study`. But rubrics + resources are written for ALL modules.
- **Hand-editing state or computing scheduling.** Never touch `.juku/state.db` or
  invent due dates — the `juku` CLI owns all of that. You only write course content
  and call `juku register`.
- **Lessons as chat or markdown.** Learner-facing material must be self-contained
  HTML (`lesson.html`, `README.html`, `index.html`) — never typed into the terminal
  or left as markdown (§8).
- **Unverified references.** Only cite links/books/papers you fetched and read this
  session (§9). No citing from memory.
- **Telling the user to build/install.** You create the env and run/validate in
  isolation, then clean up (§7) — the user never runs setup commands.
- **Bad `order_index`.** `juku register` requires unique, positive `order_index`
  values (it rejects duplicates and anything `<= 0`). Use a contiguous global `1..N`
  sequence in curriculum order — no duplicates, no zeros/negatives.
- **Omitting prerequisites or check.json.** Every concept in `manifest.json` needs a
  `prerequisites` list (use `[]` for roots); every software assignment directory needs
  a `check.json` so `/study` can validate it language-agnostically without exposing
  the test validator to the learner.
