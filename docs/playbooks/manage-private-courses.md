# Playbook: Managing private course backups (manage-private-courses)

Agent-neutral playbook. Any agent follows this to help a learner back up their
**private** course content and progress. This is infrastructure, not teaching, so the
Juku Constitution does not apply here.

## Overview

Private courses (the default lane) live under `courses/<slug>/` with progress in
`.juku/state.db`, both gitignored and therefore present only on the local machine. A
learner who wants a backup picks a destination; you relocate the private data there and
symlink it back into the repo. The destination becomes the **ground truth**; the repo
holds only symlinks, so you and the CLI keep working as if everything is local, and any
new private course the learner creates lands in the backup automatically.

You handle three situations: a fresh setup (no private data yet), a migration of
existing un-backed-up data, and reporting/relocating an already-configured backup.

**Core principle:** the backup destination is the single source of truth; the repo's
`courses` and `.juku/state.db` are just symlinks pointing into it.

## Non-negotiable safety rules

- **Private lane only.** Symlink exactly two things: `courses` (directory) and
  `.juku/state.db` (file). NEVER symlink the whole `.juku/` directory — it also holds
  `committed.db` (the public committed lane, tracked in this repo) and the local
  `backups/` snapshots directory, which must stay put.
- **Never lose data.** On migration, copy first, verify, and only then swap in symlinks.
  Park the originals (gitignored) and never auto-delete them — the learner removes them
  once satisfied.
- **SQLite is fragile.** Never plain-copy a live DB. Checkpoint the WAL, snapshot with
  sqlite's online backup (Python `Connection.backup`), and verify with
  `PRAGMA integrity_check`.
- **Keep this repo agnostic.** This playbook is tracked in a public repo. Ask the
  learner for every machine-specific value (backup path, repo name, remote URL) at
  runtime. Never hardcode a username, home path, or private repo name anywhere.
- **Don't guess the modality.** Present the options and let the learner choose; offer to
  create remote infrastructure but accept a decline.

## Running the juku CLI

The `juku` CLI is installed in the **`juku` conda env** (created by `./setup.sh`), NOT on
the global PATH. Run every `juku` command through that env:

```
conda run -n juku juku <args>
```

The bare `juku ...` forms below are shorthand — always prefix them with `conda run -n juku`.

The DB steps below use Python's `sqlite3` module (always present in the env) rather than
the `sqlite3` CLI (not guaranteed). Pass inline Python via `python -c "..."` with paths
as trailing arguments. Do NOT pipe a script into `conda run ... python -` with a heredoc:
`conda run` does not forward stdin, so the script would silently not run.

## The model

The destination mirrors the repo's private layout at its root:

```
<backup-dir>/
  courses/            real private course content
  .juku/state.db      real private progress DB
```

The repo holds two symlinks (the rest of `.juku/` stays real and local):

```
courses        -> <backup-dir>/courses
.juku/state.db -> <backup-dir>/.juku/state.db
```

The repo `.gitignore` already ignores `/courses/` and `.juku/*` (un-ignoring
`committed.db`), so these symlinks are never committed here.

## Local snapshots & recovery (separate from this backup)

This symlink backup protects against machine loss (the destination is offsite, e.g. a
git push). A second, independent layer protects against in-place corruption of the live
DB itself (a write interrupted mid-flight, a sync or git op touching the file while it
is open):

- After every write, the CLI takes an integrity-checked, timestamped snapshot of the
  state DB into `.juku/backups/` (named `state.<UTC-stamp>.db` /
  `committed.<UTC-stamp>.db`). This directory lives in the **engine repo**, not the
  symlink target, so a mishap in the backup destination cannot take the snapshots down.
  Retention is generational: the newest few snapshots plus one per day across about a
  week. A corrupt live DB is never snapshotted over good history.
- `conda run -n juku juku verify` integrity-checks the live DB and every snapshot.
- `conda run -n juku juku restore [--snapshot <path>] [--yes]` rewrites the live DB from
  the newest healthy snapshot (or a chosen one), parking the current DB under
  `.juku/backups/` as `state.pre-restore.<stamp>.db` first so the restore is reversible.
  Restore writes **through** the symlink into the private-repo target, leaving the
  symlink itself intact. Add `--committed` for the committed lane.

`.juku/backups/` is covered by the existing `.juku/*` gitignore and is engine-local: it
is NOT part of the symlinked private data and is NOT pushed offsite. The two layers are
complementary — snapshots for corruption recovery, the symlink destination for machine
loss.

## Workflow

### Step 0 — Detect current state and route

From the repo root, inspect the two paths:

```
test -L courses && echo "courses: symlink -> $(readlink courses)" || echo "courses: not a symlink"
test -L .juku/state.db && echo "state.db: symlink -> $(readlink .juku/state.db)" || echo "state.db: not a symlink"
```

Then route:

- **Both are symlinks** -> backup already configured. Report both destinations. Offer to
  (a) leave as is, or (b) relocate to a new destination (treat as a migration whose
  source is the current backup dir). Done.
- **Neither is a symlink, and private data exists** (a non-empty `courses/` directory, or
  `.juku/state.db` is a real file) -> go to **Step 2 (migrate)**.
- **Neither is a symlink, and there is no private data** (no `courses/`, no
  `.juku/state.db`) -> go to **Step 1 (fresh)**.
- **Partial or dangling** (one linked but not the other, or a symlink target is missing)
  -> STOP. Show the learner exactly what you found and agree on the fix before changing
  anything. Never clobber.

### Step 1 — Choose modality and destination, then wire it up (fresh)

1. Ask which backup modality (see Modalities) and the destination path. Convert the path
   to absolute.
2. Prepare the target per modality, then create the skeleton:
   `mkdir -p "<backup-dir>/courses" "<backup-dir>/.juku"`.
3. If `<backup-dir>` already contains juku data (existing `courses/` or `.juku/state.db`,
   e.g. an existing private repo on a new machine) -> ADOPT it: do not overwrite; just
   create the symlinks in step 4.
4. Create the symlinks (a dangling `state.db` link is fine — sqlite creates the file
   through it on first write because `<backup-dir>/.juku/` exists):
   ```
   mkdir -p .juku
   ln -s "<backup-dir>/courses" courses
   ln -s "<backup-dir>/.juku/state.db" .juku/state.db
   ```
5. Wire the modality (git: init/commit/remote/push — see Modalities). Local dir and cloud
   folder need no further wiring.
6. Verify (Step 3).

### Step 2 — Migrate existing data (copy-verify-swap, reversible)

1. **Pre-flight.** Confirm no juku session is mid-write, then checkpoint the WAL (skip if
   `.juku/state.db` does not exist yet — only `courses/` has content):
   ```
   conda run -n juku python -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); c.commit(); c.close()" .juku/state.db
   ```
2. Ask the modality and destination (absolute path); create the skeleton:
   `mkdir -p "<backup-dir>/courses" "<backup-dir>/.juku"`.
3. **Copy, do not move.** Course files copy with `cp`; the DB is taken with sqlite's
   online backup (consistent even if a write races), never `cp`:
   ```
   cp -a courses/. "<backup-dir>/courses/"
   # only if .juku/state.db exists:
   conda run -n juku python -c "import sqlite3,sys; s=sqlite3.connect(sys.argv[1]); d=sqlite3.connect(sys.argv[2]); s.backup(d); s.close(); d.close()" .juku/state.db "<backup-dir>/.juku/state.db"
   ```
4. **Verify the copy** before touching the originals. Integrity must be `ok`, and the row
   counts and file counts must match the originals:
   ```
   # integrity (expect: ok)
   conda run -n juku python -c "import sqlite3,sys; print(sqlite3.connect(sys.argv[1]).execute('PRAGMA integrity_check').fetchone()[0])" "<backup-dir>/.juku/state.db"
   # row counts — run on BOTH the original and the backup, then compare
   conda run -n juku python -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print('courses', c.execute('SELECT count(*) FROM courses').fetchone()[0], 'concept_state', c.execute('SELECT count(*) FROM concept_state').fetchone()[0])" .juku/state.db
   conda run -n juku python -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print('courses', c.execute('SELECT count(*) FROM courses').fetchone()[0], 'concept_state', c.execute('SELECT count(*) FROM concept_state').fetchone()[0])" "<backup-dir>/.juku/state.db"
   # file counts — compare
   find courses -type f | wc -l ; find "<backup-dir>/courses" -type f | wc -l
   ```
   If anything is off, STOP and investigate; do not proceed to the swap.
5. **Swap only after verification passes.** Park the originals under `.juku/` (gitignored)
   so nothing is destroyed and nothing pollutes git status:
   ```
   STAMP=$(date -u +%Y%m%dT%H%M%SZ)
   mv courses ".juku/courses.pre-backup-$STAMP"
   [ -e .juku/state.db ] && mv .juku/state.db ".juku/state.db.pre-backup-$STAMP"
   ln -s "<backup-dir>/courses" courses
   ln -s "<backup-dir>/.juku/state.db" .juku/state.db
   ```
6. **Verify through the links** (Step 3). The course list must match the pre-migration
   list.
7. Wire the modality (git: init/commit/remote/push — see Modalities).
8. **Never auto-delete** the `.juku/*.pre-backup-$STAMP` originals. Tell the learner where
   they are and that they can delete them once they have confirmed the backup is good.

### Step 3 — Verify

```
readlink courses ; readlink .juku/state.db        # both resolve to <backup-dir>
conda run -n juku juku due                          # reads through the symlink without error
```

For a migration, also re-list courses and confirm the set matches what existed before.

### Step 4 — Report

Tell the learner: the ground-truth location, that future private courses created via
learn-create now land in the backup automatically, and (git/cloud) how their data gets
offsite. For git, remind them to commit when not mid-session.

## Modalities

Offer these three (all symlink targets). Convert any path to absolute before linking.

### Local / external directory
A plain folder (a second location, an external drive, a NAS mount). Skeleton + symlink,
no further wiring. **Caveat:** if the target is removable and gets unmounted, the symlink
dangles and the CLI errors until it is remounted.

### Git repo (optionally with a private remote)
1. **Ask first whether the learner already has a private repo** for this. If yes, use it:
   ```
   cd "<backup-dir>" && git init && git add -A && git commit -m "Initial juku private backup"
   git remote add origin <remote-url> && git branch -M main && git push -u origin main
   ```
2. If they do not have one, **offer** to create it (they may decline and do it themselves):
   ```
   cd "<backup-dir>" && gh repo create <repo-name> --private --source=. --remote=origin --push
   ```
   `gh` must be installed and authenticated. If it is not, or the learner declines, do a
   local `git init` + commit and print the exact remote-add + push steps for them to run.
3. Write a `.gitignore` in `<backup-dir>` before the first commit:
   ```
   *.db-wal
   *.db-shm
   *.db-journal
   *.bak
   *.bak-*
   .DS_Store
   __pycache__/
   *.py[cod]
   .pytest_cache/
   .ruff_cache/
   .ipynb_checkpoints/
   .venv/
   ```
   The live `state.db` IS tracked (committed as a binary). Guidance: commit when not
   mid-session, since a binary DB has no readable diff and should be captured in a quiet
   state.

### Cloud-synced folder (Dropbox / Drive / iCloud / OneDrive / Syncthing)
Ask for the synced folder path; put the skeleton inside it and symlink. The sync client
handles offsite. **Caveat:** a sync that runs mid-write can produce conflict copies of the
DB — sync when idle. Syncthing is the most private (peer-to-peer, no third party).

### Not symlink-based (mention only)
restic, borg, and rclone-to-a-bucket are snapshot/mirror tools, not directories you can
symlink into, so this playbook does not set them up. If the learner wants one, they point
it at `<backup-dir>` separately, on top of any of the above.

## Common mistakes

- **Symlinking all of `.juku/`.** Only `.juku/state.db`. Linking the whole directory drags
  `committed.db` and the `backups/` snapshots into the private backup and breaks the
  committed lane.
- **Moving before verifying.** Always copy + verify (integrity check, row counts, file
  counts) before parking originals and creating symlinks.
- **Plain-copying the live DB.** Use sqlite's online backup (Python `Connection.backup`),
  not `cp`, for `state.db`.
- **Deleting the originals.** Leave the `.juku/*.pre-backup-*` copies for the learner.
- **Overwriting an existing backup dir.** If the destination already has juku data, adopt
  it; if both sides have data, ask which is ground truth. Never clobber.
- **Hardcoding personal paths.** This playbook stays agnostic — ask for paths/names/URLs
  at runtime; write nothing machine-specific into this repo.
- **Touching the committed lane.** This workflow is private-lane only; `committed/` and
  `.juku/committed.db` are never symlinked or moved.

## Quick reference

| Need | Do |
|------|----|
| Detect config | `test -L courses` ; `test -L .juku/state.db` |
| Skeleton | `mkdir -p "<backup-dir>/courses" "<backup-dir>/.juku"` |
| Copy courses | `cp -a courses/. "<backup-dir>/courses/"` |
| Snapshot DB | `conda run -n juku python -c "import sqlite3,sys; s=sqlite3.connect(sys.argv[1]); d=sqlite3.connect(sys.argv[2]); s.backup(d); s.close(); d.close()" .juku/state.db "<backup-dir>/.juku/state.db"` |
| Verify DB | `conda run -n juku python -c "import sqlite3,sys; print(sqlite3.connect(sys.argv[1]).execute('PRAGMA integrity_check').fetchone()[0])" "<backup-dir>/.juku/state.db"` |
| Symlink | `ln -s "<backup-dir>/courses" courses` ; `ln -s "<backup-dir>/.juku/state.db" .juku/state.db` |
| Verify resolve | `readlink courses` ; `conda run -n juku juku due` |
