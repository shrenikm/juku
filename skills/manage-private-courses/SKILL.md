---
name: manage-private-courses
description: Use when the user wants to set up, back up, or relocate a backup for their PRIVATE juku courses and progress — "manage my private courses", "set up my private courses", "back up my private courses", "where are my private courses backed up", "move my courses to a private repo / drive / folder". Wires the private lane (courses/ + .juku/state.db) to a user-chosen backup destination via symlinks, and safely migrates existing un-backed-up data. NOT for creating a course (learn-create) or studying one (study).
---

# manage-private-courses

This skill wraps the agent-neutral playbook, which is the single source of truth.

**REQUIRED: read and follow `docs/playbooks/manage-private-courses.md` in full** before
doing anything. It contains the complete workflow (detect current state, choose a
backup modality, create the symlinks, and safely migrate any existing private data so
the backup destination becomes the ground truth).

**The `juku` CLI lives in the `juku` conda env** (created by `./setup.sh`), not on the
global PATH. Always run it as `conda run -n juku juku <args>` — never bare `juku`.
