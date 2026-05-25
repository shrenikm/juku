# AGENTS.md — Juku agent guide

## What is juku

Juku ("cram school") is a personal accelerated-learning system. For any topic, an
agent researches it, builds a basics-to-expert course, and acts as an unforgiving
professor: teaching, drilling, and refusing to advance until each concept is genuinely
mastered, with FSRS spaced repetition for long-term retention. The `juku` Python CLI
is the bookkeeping engine — it manages state, FSRS scheduling, and course registration.
You run it; the user never types it. To discover what it can do, run `juku --help`.

## Private data

`courses/` and `.juku/` are gitignored. Never commit learner data, course content,
or anything under those directories.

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
