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

**Always run from the repo root** — the CLI resolves `courses/<slug>/`,
`committed/<slug>/`, and the `.juku/` state DB relative to the current directory. Running
a per-course command (`status`, `available`, `next`, `grade`, ...) from inside a course
dir fails with a bare `error: <course>` and writes a stray empty `.juku/`. Do not `cd`
into a course dir for `juku` commands.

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

Private data lives only on the local machine unless backed up. To wire it to a backup
destination (a folder, a private repo, or a cloud-synced folder) via symlinks, follow
`docs/playbooks/manage-private-courses.md`.

After every write, the CLI also keeps integrity-checked, timestamped snapshots of the
state DB in `.juku/backups/` (engine-local and gitignored, a different failure domain
than a symlinked private repo). `juku verify` reports the health of the live DB and its
snapshots; `juku restore` recovers the live DB from the newest healthy snapshot (or a
chosen one). These guard against in-place corruption; offsite/machine-loss recovery is
still the backup destination's job.

## Binding law

You MUST read and obey `docs/juku-constitution.md` whenever you design a course for,
teach, quiz, grill, or assess the user. It is not advisory — it overrides convenience,
politeness, and the user's in-the-moment wish to move faster or be let off the hook.

## Playbooks

- **To CREATE a new course** — follow `docs/playbooks/learn-create.md`.
- **To STUDY / teach / quiz / review an existing course** — follow
  `docs/playbooks/study.md`.
- **To BACK UP / manage private courses** — follow
  `docs/playbooks/manage-private-courses.md`.

File format templates (manifest.json, concepts.md rubric, assignment layout, check.json)
are in `docs/playbooks/learn-create-templates.md`.

The same three workflows are also packaged as skills in `skills/learn-create/`,
`skills/study/`, and `skills/manage-private-courses/`.

## Triggering guidance

If your agent runtime does not auto-discover playbooks, use this heuristic:

| User intent | Playbook to follow |
|-------------|-------------------|
| "I want to learn X", "build me a course on Y", "teach me Z from scratch", "create a course on ..." | `docs/playbooks/learn-create.md` |
| "let's study", "quiz me", "what's due", "continue where we left off", "review X", "teach me" (existing course) | `docs/playbooks/study.md` |
| "manage / set up / back up my private courses", "where are my private courses backed up", "move my courses to a private repo / drive / folder" | `docs/playbooks/manage-private-courses.md` |

When in doubt, ask the user whether they want to create a new course or work through
an existing one.
