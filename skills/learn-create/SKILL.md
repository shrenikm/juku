---
name: learn-create
description: Use when the user wants to create a brand-new juku learning course or start learning a topic from scratch - e.g. "build me a course on X", "I want to learn Y", "teach me Z from the basics", "create a course on ...". For generating a new course (curriculum, rubrics, Module 1, env) and registering it into juku. NOT for resuming, studying, quizzing, or reviewing an existing course.
---

# learn-create

This skill wraps the agent-neutral playbook, which is the single source of truth.

**REQUIRED: read and follow `docs/playbooks/learn-create.md` in full** before doing
anything. It contains the complete course-creation workflow (scope interview →
research → curriculum approval → generation → register). The Juku Constitution
(`docs/juku-constitution.md`) is binding throughout, and
`docs/playbooks/learn-create-templates.md` has the file-format templates.

**The `juku` CLI lives in the `juku` conda env** (created by `./setup.sh`), not on the
global PATH. Always run it as `conda run -n juku juku <args>` — never bare `juku`.
