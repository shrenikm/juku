# Juku — Private Courses / Open-Source Engine: Decision

Date: 2026-05-25
Status: Accepted

## Decision

Juku is open source. The repository ships **only the engine** — the `juku` Python
package, the skills (`learn-create`, future `/study`), docs, and config. It does
**NOT** commit any course content, learner notes, or learning state.

All learning data is **private and local by default**:

- Course content lives under `courses/<slug>/` — **gitignored**.
- All state databases live under `.juku/` (e.g. `.juku/state.db`) — **gitignored**.

## Why

Course material and progress inevitably contain personal information about the
user (what they are studying, what they struggle with, free-form notes, session
history). That must not land in a public repo. Keeping it local by default makes
the project safe to open-source and shareable without leaking anyone's data.

A forker who *wants* to version their own courses can opt in by un-ignoring
`courses/` and/or `.juku/` in their fork. The project does not do this by default.

## Consequences

- Reverses the earlier "commit progress to git" decision (Slice 1 design) and
  supersedes the per-course committed-vs-local feature (which was implemented and
  then reverted): there is a single store (`.juku/state.db`) and a single
  `courses/` dir, both gitignored. No `--local` flag, no second DB.
- `.gitignore` ignores `/courses/` and `.juku/`.
- `learn-create` always writes to `courses/<slug>/` and registers to the default
  store; it does not ask a commit-vs-local question.
- The package/skills/tests/docs remain committed (the engine).
- Follow-up (not blocking): add a README and LICENSE for the open-source release.
