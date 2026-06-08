---
name: study
description: Use when the user wants to study, learn, practice, be quizzed or grilled, do a review, or continue an EXISTING juku course — "teach me", "let's study", "quiz me", "what's due", "continue where we left off", "review X". NOT for creating a new course (that is learn-create).
---

# study

This skill wraps the agent-neutral playbook, which is the single source of truth.

**REQUIRED: read and follow `docs/playbooks/study.md` in full** before doing
anything. It contains the complete teaching workflow (session entry, the mastery
gauntlet, language-agnostic assignment validation, FSRS grading, focused-recall
reviews, and just-in-time generation). The Juku Constitution
(`docs/juku-constitution.md`) is binding throughout.

**The `juku` CLI lives in the `juku` conda env** (created by `./setup.sh`), not on the
global PATH. Always run it as `conda run -n juku juku <args>` — never bare `juku`.
