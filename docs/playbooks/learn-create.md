# Playbook: Creating a course (learn-create)

Agent-neutral playbook. Any agent follows this to create a juku course. The Juku Constitution (`docs/juku-constitution.md`) is binding.

## Overview

Generate a complete juku course for a topic: research it, design a basics-to-expert
curriculum, write the mastery rubrics and starting material, and register it so
the study playbook can teach it. The user only ever talks naturally; you run the `juku`
CLI for them and write the course files.

**Core principle:** research first, get the curriculum approved before heavy
generation, and generate depth in tiers (rubrics for everything, full content for
Module 1 only, the rest just-in-time later).

**REQUIRED BACKGROUND:** the courses you generate are taught and graded under the
Juku Constitution (`docs/juku-constitution.md`) — an unforgiving mastery gate, an
escalating multi-angle gauntlet, and no hints. Design every rubric and assignment to
that bar: they must demand deep conceptual mastery, not surface recall.

Four Constitution rules shape what you produce here:
- **§8 — material is HTML.** Teaching content (lessons, explanations, worked
  examples, diagrams) and assignment prompts are well-formatted, self-contained HTML
  files the learner opens in a browser — never markdown dumped into chat.
- **§9 — verified references only.** Every link/book/paper you cite must be fetched
  and read (WebFetch) this session before citing. Never cite from memory.
- **§11 — self-contained material.** Cover everything the course needs and leave
  nothing dangling: every term, symbol, API, or piece of jargon the material uses
  must be either explained where it appears or linked to a verified reference the
  learner can follow. Never leave something mentioned but unexplained with no way to
  look it up — that forces the learner to go googling, which the course exists to
  prevent. Terseness is fine; dangling dependencies are not.
- **§7 — you own the toolchain.** For software courses you set up the isolated env,
  run/build/validate, and clean up — never the user.

## Running the juku CLI

The `juku` CLI is installed in the **`juku` conda env** (created by `./setup.sh` at the
repo root), NOT on the global PATH. Bare `juku ...` will fail with "command not found".
Run every `juku` command in this playbook through that env:

```
conda run -n juku juku <args>
```

So `juku scaffold ...` is run as `conda run -n juku juku scaffold ...`, `juku register
...` as `conda run -n juku juku register ...`, and so on. The bare `juku ...` forms shown
below are shorthand — always prefix them with `conda run -n juku`.

## Workflow

Follow these steps in order. Step 3 is a hard gate.

1. **Scope interview — lead with the objective.** Your FIRST question is always the
   learner's **objective** (Constitution §0): learning is seldom the goal in itself,
   so ask what they want to *do* with this. Unless they have already stated it,
   you MUST ask before anything else — never assume it. Probe for the concrete "so
   that": a specific skill, an application, a project, a goal they are working toward,
   or gaps to fill. The objective may be narrow and applied ("learn C++ so I can
   write a physics engine", "Pandas to clean my survey data") or deliberately broad
   ("all of functional programming, comprehensively") — both are valid, but you must
   find out which. Then ask the rest: prior knowledge, depth target (default:
   expert), and confirm the domain (`theory` / `software` / `other` — infer it from
   the topic and confirm). Shape the curriculum, emphasis, depth, and assignments to
   the stated objective. If they genuinely give none, build a thorough, expansive
   course covering the topic comprehensively. Keep it to a few questions, but the
   objective question is non-negotiable.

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

4. **Ask the privacy choice, then scaffold.** Once the curriculum is approved, ask
   the learner one logistics question: **"Keep this course private (local-only,
   gitignored), or commit it to your repo (versioned)?"** Default to **private** —
   course content and progress contain personal learning data, so private is the
   safe default; committing is an explicit opt-in. The answer picks the **lane** the
   course's content and state live in, and you carry it through register and the whole
   study lifecycle:

   | Lane | Content dir | State DB | Git |
   |------|-------------|----------|-----|
   | **private** (default) | `courses/<slug>/` | `.juku/state.db` | gitignored |
   | **committed** (opt-in) | `committed/<slug>/` | `.juku/committed.db` | tracked |

   Then create the directory skeleton (slug is kebab-case, e.g. `basic-python`).
   Run all `juku` commands from the project root.
   - **Private:** `juku scaffold <slug> --title "<title>" --domain <domain>`
     (writes to `./courses/<slug>/`).
   - **Committed:** `juku scaffold <slug> --title "<title>" --domain <domain> --courses-dir committed`
     (writes to `./committed/<slug>/`).

5. **Generate (in tiers).** Module directories are `modules/NN-<module-slug>/` where
   `NN` is the zero-padded module number in curriculum order (`01`, `02`, ...) and
   `<module-slug>` is the kebab-case of the module title (e.g. "For Loops" →
   `03-for-loops`).
   - **For ALL modules:** write each module's `concepts.md` — every concept gets a
     short explanation, an explicit **mastery rubric**, and curated **resources**
     (only references you VERIFIED in Step 2, per §9). `concepts.md` is internal
     (agent-facing rubric prose, not shown to the learner), so markdown is fine. The
     rubric is the bar the study playbook grills against under the Constitution, so
     write demanding, checkable criteria that target deep understanding — the "why",
     edge cases, failure modes, prediction, debugging, and application — not just
     recall. It must support an escalating, multi-angle gauntlet. Rubrics must exist
     for every concept now, since the study playbook gates on them.
   - **For MODULE 1 ONLY:** write the learner-facing teaching content as
     **`lesson.html`** (§8): a self-contained, well-formatted HTML doc (inline CSS,
     semantic sections, code in `<pre><code>`, diagrams as inline SVG, and the
     verified references as real `<a href>` links). Make it **self-sufficient (§11)**:
     every term, symbol, or API the lesson uses must be either defined where it appears
     or linked to a verified reference the learner can follow — never mention something
     and leave it unexplained with no way to look it up. After drafting, re-read the
     lesson and fix any dangling, undefined term you find. Plus runnable
     `assignments/<concept-key>/` for software topics: **`README.html`** (the task
     prompt + acceptance criteria, also HTML), `starter.py`, and a `test_solution.py`
     validator. "Validator" means the study playbook runs it against the learner's
     edited `starter.py` and does NOT show its contents to the learner (not OS-hidden
     — it lives in the assignment dir; the learner works from the README + starter).
   - **Course landing page:** write `index.html` — a self-contained HTML page with
     the course overview and links to each module's `lesson.html`. This is the
     learner's entry point.
   - **Later modules:** do NOT write `lesson.html` or assignments now — the study
     playbook generates them just-in-time and adaptively when the learner reaches
     them.
   - Fill in `course.md` (overview, sources, and the real `Freshness:` date from
     your research), the approved outline in `curriculum.md`, and
     `env/environment.yml` — set its Python to the version you researched (do NOT
     leave the scaffold's placeholder default) and pin deps with `==`. Leave the
     scaffolded `learner-notes.md` as-is — the study playbook appends to it later.
   - Write `manifest.json` — the registration artifact (see templates). Include a
     `prerequisites` list for every concept: root concepts use `[]`; others list the
     keys of concepts they directly depend on. Prerequisites must reference existing
     keys in the same course and the graph must be acyclic with no self-loops.
   - For each software assignment, ALSO write a `check.json` next to `starter.py`
     and `test_solution.py` containing the language-agnostic validation spec
     (`language`, `env`, `check`, `cleanup`). The study playbook uses this to run
     and grade the assignment — see `docs/playbooks/learn-create-templates.md` for
     the exact format and a non-Python example.

6. **Register (into the chosen lane).** Pass `--committed` for committed courses;
   omit it for private ones (the default store). Use the same flag when verifying.
   - **Private:** `juku register courses/<slug>/manifest.json`, then
     `juku status <slug>` and `juku next <slug>`.
   - **Committed:** `juku register committed/<slug>/manifest.json --committed`, then
     `juku status <slug> --committed` and `juku next <slug> --committed`.

   Verify the concepts are listed and all `not_started`, and that `next` returns the
   first concept.

7. **Validate Module 1 assignments (you own the toolchain, §7).** For software
   courses, create the course's isolated conda env
   (`conda env create -f courses/<slug>/env/environment.yml`) yourself — never ask
   the user to. Confirm each Module 1 `test_solution.py` passes against a correct
   reference solution and fails against the starter, running everything inside that
   env. Restore the starter afterward and remove any temporary build/output
   artifacts. The study playbook reuses this env later; the user never runs
   build/setup commands.

8. **Offer a backup — first private course only (private lane).** If you just created a
   *private* course and no backup is configured yet, offer to set one up. Detect "not
   configured" with `test -L courses` — if `courses` is already a symlink a backup
   exists, so skip silently. When it is a real directory and this is the learner's first
   private course, briefly note that their private course content and progress currently
   live only on this machine, and offer to back them up (a local/external folder, a
   private git repo, or a cloud-synced folder). If they accept, follow
   `docs/playbooks/manage-private-courses.md` (it migrates the just-created course
   safely). If they decline, continue — it can be set up later by asking to "back up my
   private courses". Committed courses skip this entirely; they are already versioned in
   the repo.

See `docs/playbooks/learn-create-templates.md` for the exact file formats (concepts.md
rubric, assignment layout, manifest.json).

## File layout

The course root is `courses/<slug>/` for private courses or `committed/<slug>/` for
committed ones (the lane chosen in Step 4); the internal structure is identical. The
paths below show the private lane.

`juku scaffold` creates the skeleton (you fill these in):
```
courses/<slug>/
  course.md          overview, domain, freshness_date, sources
  curriculum.md      the approved outline
  learner-notes.md   adaptive log (leave as-is; study playbook appends)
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

For committed courses, scaffold with `--courses-dir committed`, register with
`--committed`, and substitute `committed/` for `courses/` in every path below.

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
  modules are JIT in the study playbook. But rubrics + resources are written for ALL
  modules.
- **Hand-editing state or computing scheduling.** Never touch `.juku/state.db` or
  invent due dates — the `juku` CLI owns all of that. You only write course content
  and call `juku register`.
- **Lessons as chat or markdown.** Learner-facing material must be self-contained
  HTML (`lesson.html`, `README.html`, `index.html`) — never typed into the terminal
  or left as markdown (§8).
- **Unverified references.** Only cite links/books/papers you fetched and read this
  session (§9). No citing from memory.
- **Dangling, undefined terms.** Leaving a term, symbol, or API mentioned in the
  material but never explained and never linked to a verified reference (§11). The
  course must be self-sufficient — define it inline or point to a reference; never make
  the learner go googling. Re-read each lesson after drafting and close any such gap.
- **Telling the user to build/install.** You create the env and run/validate in
  isolation, then clean up (§7) — the user never runs setup commands.
- **Bad `order_index`.** `juku register` requires unique, positive `order_index`
  values (it rejects duplicates and anything `<= 0`). Use a contiguous global `1..N`
  sequence in curriculum order — no duplicates, no zeros/negatives.
- **Omitting prerequisites or check.json.** Every concept in `manifest.json` needs a
  `prerequisites` list (use `[]` for roots); every software assignment directory needs
  a `check.json` so the study playbook can validate it language-agnostically without
  exposing the test validator to the learner.
- **Not asking the objective first.** Constitution §0 is non-negotiable: elicit the
  concrete objective before research or outlining unless the learner already stated
  it. Never assume it.
- **Mismatched lane.** A committed course must be scaffolded under `committed/`,
  registered with `--committed`, and queried with `--committed` everywhere. Mixing a
  `committed/<slug>/` content dir with a private (`state.db`) registration — or vice
  versa — strands the course's state in the wrong store.
