# Juku — Committed vs Local Courses: Design

Date: 2026-05-25
Status: SUPERSEDED (2026-05-25). The project decided to open-source only the engine
and keep ALL course content and progress private (gitignored) by default, so the
per-course committed-vs-local distinction was dropped and its implementation
reverted. See `docs/superpowers/specs/2026-05-25-juku-private-courses-decision.md`.

## Purpose

Let the user choose, per course, whether it is **committed** to the repo (travels
with their fork, versioned) or **local-only** (stays on their machine, never
committed). `learn-create` asks at the start; everything routes accordingly.

This extends Slice 2 (learn-create) and is built before the pilot.

## The two scopes

| | Committed | Local-only |
|---|---|---|
| Content dir | `courses/<slug>/` (tracked) | `local/<slug>/` (gitignored) |
| State DB | `.juku/state.db` (tracked) | `.juku/local.db` (gitignored) |

`.gitignore` adds `/local/` and `.juku/local.db`. Crucially it must NOT ignore
`.juku/state.db` (committed progress stays committed). Local courses keep their
content AND their progress entirely out of git.

## Why a second DB

There is one global `.juku/state.db` today, committed. If a local-only course
registered into it, the course's existence and progress would leak into git. SQLite
files are atomic — you cannot partially ignore one. So local state lives in a
separate, gitignored `.juku/local.db`. A course's progress lives in the DB matching
its scope.

## CLI changes

A db-resolution helper selects the store path:

```
_resolve_db(db, local):  db if db is not None
                         else LOCAL_DB_PATH if local
                         else DEFAULT_DB_PATH
```

- **Per-course commands** (`register`, `status`, `next`, `grade`, `reset`) gain a
  `--local` boolean. `--db PATH` remains an explicit override that wins if given
  (used by tests). Precedence: `--db` > `--local` > default (`.juku/state.db`).
- **`register --local`** registers into `.juku/local.db`.
- **`due`** is inherently cross-scope. With no `--db`, it scans BOTH standard DBs
  (`.juku/state.db` and `.juku/local.db`, whichever already exist on disk), merges
  the results, and sorts by `due`. With an explicit `--db PATH`, it queries only
  that DB (single-DB path, used by tests). It must NOT create a `local.db` that does
  not exist (check existence before opening, since opening a Store creates the file).

`LOCAL_DB_PATH = Path(".juku") / "local.db"` is added to `constants.py`.

The agent/skill knows a course's scope from where its content lives, so it passes
`--local` for local courses. `due` needs no flag — it always considers both.

## learn-create changes

At the start of the workflow (after the scope interview, before scaffolding), the
skill asks: **"Commit this course to your repo, or keep it local-only?"** Then:

- Committed: scaffold with `--courses-dir courses`; `juku register
  courses/<slug>/manifest.json`.
- Local-only: scaffold with `--courses-dir local`; `juku register
  local/<slug>/manifest.json --local`.

`/study` (Slice 3) will likewise pass `--local` for local courses, inferred from the
content directory. The `scaffold` command already takes `--courses-dir`, so no
scaffold change is needed.

## Testing

- `register --local` writes to `local.db`; `status --local` reads it; a committed
  `register` (no flag) is unaffected and isolated from the local DB.
- `--db` override still works and takes precedence over `--local`.
- `due` with no `--db` merges concepts due across both DBs, sorted by due; it does
  not create a missing `local.db`.
- `due` with an explicit `--db` queries only that DB.

## Conventions

attrs, type hints, deps pinned, Ruff, pytest, the Slice 1 exception hierarchy. CLI
keeps the uniform `(JukuError, ValueError)` + `Exit(1)` + `finally: store.close()`
pattern.
