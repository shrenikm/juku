# AGENTS.md — Juku agent guide

## What is juku

Juku ("cram school") is a personal accelerated-learning system. For any topic, an
agent researches it, builds a basics-to-expert course, and acts as an unforgiving
professor: teaching, drilling, and refusing to advance until each concept is genuinely
mastered, with FSRS spaced repetition for long-term retention. The `juku` Python CLI
is the bookkeeping engine — it manages state, FSRS scheduling, and course registration.
You run it; the user never types it.

The CLI is installed in the **`juku` conda env** (created by `./setup.sh`), NOT on the
global PATH — run every command as `conda run -n juku juku <args>`. To discover what it
can do, run `conda run -n juku juku --help`. Throughout the playbooks the bare `juku ...`
form is shorthand for `conda run -n juku juku ...`.

## Course lanes and privacy

Each course is created in one of two lanes (the learner is asked at creation;
**private is the default**):

- **Private (default):** content under `courses/<slug>/`, state in `.juku/state.db` —
  both gitignored, never committed. This is personal learning data.
- **Committed (opt-in):** content under `committed/<slug>/`, state in
  `.juku/committed.db` — both tracked, versioned with the repo.

Carry the lane through every `juku` command: committed courses take `--committed` on
the per-course commands (`register`, `status`, `next`, `available`, `grade`, `reset`);
`juku due` spans both lanes automatically. Never commit anything under `courses/` or
`.juku/state.db`.

## Binding law

You MUST read and obey `docs/juku-constitution.md` whenever you design a course for,
teach, quiz, grill, or assess the user. It is not advisory — it overrides convenience,
politeness, and the user's in-the-moment wish to move faster or be let off the hook.

## Playbooks

- **To CREATE a new course** — follow `docs/playbooks/learn-create.md`.
- **To STUDY / teach / quiz / review an existing course** — follow
  `docs/playbooks/study.md`.

File format templates (manifest.json, concepts.md rubric, assignment layout, check.json)
are in `docs/playbooks/learn-create-templates.md`.

## Triggering guidance

If your agent runtime does not auto-discover playbooks, use this heuristic:

| User intent | Playbook to follow |
|-------------|-------------------|
| "I want to learn X", "build me a course on Y", "teach me Z from scratch", "create a course on ..." | `docs/playbooks/learn-create.md` |
| "let's study", "quiz me", "what's due", "continue where we left off", "review X", "teach me" (existing course) | `docs/playbooks/study.md` |

When in doubt, ask the user whether they want to create a new course or work through
an existing one.

## Note for Claude Code users

Claude Code users get `learn-create` and `study` as native skills that wrap these
same playbooks — the playbooks here are the single source of truth. The skills simply
invoke them with Claude-specific tooling (WebFetch, xdg-open, conda, etc.) already
wired in.
