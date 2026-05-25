# learn-create Skill (Slice 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. NOTE: Tasks 1-2 are standard TDD and subagent-friendly. Task 3 (skill authoring) and Task 4 (interactive pilot) are NOT pure-code TDD — they run in the main session (Task 3 uses superpowers:writing-skills; Task 4 needs the user's curriculum approval). Do not dispatch Tasks 3-4 to autonomous subagents.

**Goal:** Build the `learn-create` skill that researches a topic, designs a basics-to-expert curriculum, generates rubrics + Module 1 + env, and registers the course into the juku store — plus the small package helpers it relies on.

**Architecture:** Deterministic, testable pieces live in the `juku` package: stricter manifest validation on the `register` path, and a `scaffold` command/function that creates a course directory skeleton. The skill itself is a Claude Code project skill (`.claude/skills/learn-create/`) that orchestrates the research/curriculum/generation workflow and shells out to the `juku` CLI. The pilot generates the `basic-python` course end-to-end.

**Tech Stack:** Python 3.12, attrs, Typer, pytest, Ruff; Claude Code skill (Markdown). Builds on the merged Slice 1 + FSRS package.

**Spec:** `docs/superpowers/specs/2026-05-24-juku-learn-create-skill-design.md`

---

## File Structure

- `src/juku/cli.py` — add `_validate_concepts` helper called from `_load_manifest`; add a `scaffold` command.
- `src/juku/scaffold.py` — new: `scaffold_course(...)` creates the course directory skeleton (pure-ish, deterministic, takes `today`).
- `tests/test_cli.py` — add manifest-validation rejection cases (via `CliRunner`) and `scaffold` command smoke tests.
- `tests/test_scaffold.py` — new: unit tests for `scaffold_course`.
- `.claude/skills/learn-create/SKILL.md` — the skill (authored via writing-skills).
- `.claude/skills/learn-create/references/` — content templates (rubric, assignment, course files).
- `courses/basic-python/**` — the pilot course (produced in Task 4, committed).

Validation lives at the `register` choke point and in a dedicated `scaffold` module so the skill never hand-creates directories or risks registering malformed state.

---

### Task 1: Stricter manifest validation on `register`

**Files:**
- Modify: `src/juku/cli.py`
- Test: `tests/test_cli.py`

`register` already wraps `KeyError`/`ValueError`/`OSError` from manifest parsing as `ManifestError` (so an unknown `domain` is already rejected, since `DomainType("bogus")` raises `ValueError`). This task adds semantic validation of the concepts list: non-empty, unique keys, positive and unique `order_index`.

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_cli.py` (the `runner`, `app`, and `Path` import already exist):
```python
def _write_bad_manifest(tmp_path: Path, concepts: list, domain: str = "software") -> Path:
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {
                "slug": "x",
                "title": "X",
                "domain": domain,
                "freshness_date": "2026-05-24",
                "concepts": concepts,
            }
        )
    )
    return path


def test_register_empty_concepts_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_bad_manifest(tmp_path, [])
    result = runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    assert result.exit_code == 1


def test_register_duplicate_keys_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_bad_manifest(
        tmp_path,
        [
            {"key": "a", "title": "A", "order_index": 1},
            {"key": "a", "title": "A2", "order_index": 2},
        ],
    )
    result = runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    assert result.exit_code == 1


def test_register_duplicate_order_index_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_bad_manifest(
        tmp_path,
        [
            {"key": "a", "title": "A", "order_index": 1},
            {"key": "b", "title": "B", "order_index": 1},
        ],
    )
    result = runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    assert result.exit_code == 1


def test_register_non_positive_order_index_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_bad_manifest(
        tmp_path, [{"key": "a", "title": "A", "order_index": 0}]
    )
    result = runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    assert result.exit_code == 1


def test_register_unknown_domain_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_bad_manifest(
        tmp_path, [{"key": "a", "title": "A", "order_index": 1}], domain="bogus"
    )
    result = runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    assert result.exit_code == 1
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `conda run -n juku pytest tests/test_cli.py -k "exits_1 and (concepts or keys or order_index or domain)" -v`
Expected: the empty/duplicate/non-positive cases FAIL (currently register would accept duplicate/empty/zero-order_index). The `unknown_domain` case already passes (already rejected). It is fine for some to pass at this point; the duplicate/empty/non-positive ones must fail.

- [ ] **Step 3: Add `_validate_concepts` and call it**

In `src/juku/cli.py`, add this function near `_load_manifest` (above it):
```python
def _validate_concepts(concepts: list[Concept]) -> None:
    """
    Validate a manifest's concept list before registration.

    Concepts must be non-empty with unique keys and unique, positive
    order_index values, so the hard-gate ordering is well defined.
    """
    if not concepts:
        raise ManifestError("manifest has no concepts")
    keys = [c.key for c in concepts]
    if len(set(keys)) != len(keys):
        raise ManifestError("manifest has duplicate concept keys")
    order_indices = [c.order_index for c in concepts]
    if any(order_index <= 0 for order_index in order_indices):
        raise ManifestError("concept order_index values must be positive")
    if len(set(order_indices)) != len(order_indices):
        raise ManifestError("manifest has duplicate order_index values")
```

Then in `_load_manifest`, after the `try/except` that builds `meta` and `concepts` and before `return meta, concepts`, add the validation call:
```python
    _validate_concepts(concepts)
    return meta, concepts
```
(`ManifestError` is already imported in `cli.py`. `_validate_concepts` raises `ManifestError`, which the `register` command already catches and turns into an exit-1.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `conda run -n juku pytest tests/test_cli.py -v`
Expected: PASS (all, including the five new rejection cases and the existing happy-path tests)

- [ ] **Step 5: Commit**

```bash
git add src/juku/cli.py tests/test_cli.py
git commit -m "feat: validate manifest concepts on register"
```

---

### Task 2: `scaffold` command and module

**Files:**
- Create: `src/juku/scaffold.py`
- Modify: `src/juku/cli.py`
- Test: `tests/test_scaffold.py`, `tests/test_cli.py`

`scaffold_course` creates the empty course directory skeleton so the skill never hand-creates directories. It is deterministic (takes `today`) and refuses to clobber an existing course.

- [ ] **Step 1: Write the failing unit tests**

Create `tests/test_scaffold.py`:
```python
import datetime

import pytest

from juku.enums import DomainType
from juku.scaffold import scaffold_course

TODAY = datetime.date(2026, 5, 25)


def test_scaffold_creates_skeleton(tmp_path):
    course_dir = scaffold_course(
        tmp_path, "basic-python", "Basic Python", DomainType.SOFTWARE, TODAY
    )
    assert course_dir == tmp_path / "basic-python"
    assert (course_dir / "course.md").is_file()
    assert (course_dir / "curriculum.md").is_file()
    assert (course_dir / "learner-notes.md").is_file()
    assert (course_dir / "env" / "environment.yml").is_file()
    assert (course_dir / "env" / "setup.md").is_file()
    assert (course_dir / "modules").is_dir()


def test_scaffold_course_md_seeded_with_metadata(tmp_path):
    course_dir = scaffold_course(
        tmp_path, "basic-python", "Basic Python", DomainType.SOFTWARE, TODAY
    )
    text = (course_dir / "course.md").read_text()
    assert "Basic Python" in text
    assert "software" in text
    assert "2026-05-25" in text


def test_scaffold_refuses_existing_course(tmp_path):
    scaffold_course(tmp_path, "dup", "Dup", DomainType.THEORY, TODAY)
    with pytest.raises(FileExistsError):
        scaffold_course(tmp_path, "dup", "Dup", DomainType.THEORY, TODAY)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `conda run -n juku pytest tests/test_scaffold.py -v`
Expected: FAIL with "No module named 'juku.scaffold'"

- [ ] **Step 3: Create `src/juku/scaffold.py`**

```python
"""
Create the on-disk directory skeleton for a new course.
"""

import datetime
from pathlib import Path

from juku.enums import DomainType


def scaffold_course(
    courses_dir: Path,
    slug: str,
    title: str,
    domain: DomainType,
    today: datetime.date,
) -> Path:
    """
    Create the empty course skeleton under courses_dir and return its path.

    Raises FileExistsError if the course directory already exists, so an
    existing course is never clobbered.
    """
    course_dir = Path(courses_dir) / slug
    if course_dir.exists():
        raise FileExistsError(str(course_dir))

    (course_dir / "env").mkdir(parents=True)
    (course_dir / "modules").mkdir()

    (course_dir / "course.md").write_text(
        f"# {title}\n\n"
        f"Domain: {domain.value}\n"
        f"Created: {today.isoformat()}\n\n"
        "## Overview\n\n"
        "(Filled in by learn-create after research.)\n\n"
        "## Sources\n\n"
        "(Filled in by learn-create after research.)\n"
    )
    (course_dir / "curriculum.md").write_text(
        f"# Curriculum: {title}\n\n"
        "(The approved module -> lesson -> concept outline, filled in by "
        "learn-create.)\n"
    )
    (course_dir / "learner-notes.md").write_text(
        f"# Learner Notes: {title}\n\n"
        "Running log of struggles, misconceptions, and what clicked. Appended "
        "by /study; read by just-in-time lesson generation.\n"
    )
    (course_dir / "env" / "environment.yml").write_text(
        f"# Conda environment for {title}. Filled in by learn-create.\n"
        f"name: juku-{slug}\n"
        "channels:\n"
        "  - conda-forge\n"
        "dependencies:\n"
        "  - python=3.12\n"
    )
    (course_dir / "env" / "setup.md").write_text(
        f"# Setup notes: {title}\n\n(Filled in by learn-create if needed.)\n"
    )
    return course_dir
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `conda run -n juku pytest tests/test_scaffold.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Write the failing CLI test for the scaffold command**

Add to `tests/test_cli.py`:
```python
def test_scaffold_command_creates_course(tmp_path):
    courses = tmp_path / "courses"
    result = runner.invoke(
        app,
        [
            "scaffold",
            "basic-python",
            "--title",
            "Basic Python",
            "--domain",
            "software",
            "--courses-dir",
            str(courses),
        ],
    )
    assert result.exit_code == 0
    assert (courses / "basic-python" / "course.md").is_file()


def test_scaffold_command_bad_domain_exits_1(tmp_path):
    courses = tmp_path / "courses"
    result = runner.invoke(
        app,
        [
            "scaffold",
            "x",
            "--title",
            "X",
            "--domain",
            "bogus",
            "--courses-dir",
            str(courses),
        ],
    )
    assert result.exit_code == 1


def test_scaffold_command_existing_exits_1(tmp_path):
    courses = tmp_path / "courses"
    args = [
        "scaffold",
        "dup",
        "--title",
        "Dup",
        "--domain",
        "theory",
        "--courses-dir",
        str(courses),
    ]
    assert runner.invoke(app, args).exit_code == 0
    assert runner.invoke(app, args).exit_code == 1
```

- [ ] **Step 6: Run the CLI test to verify it fails**

Run: `conda run -n juku pytest tests/test_cli.py -k scaffold -v`
Expected: FAIL (no `scaffold` command yet)

- [ ] **Step 7: Add the `scaffold` command to `cli.py`**

In `src/juku/cli.py`, add the import for the scaffold function near the other juku imports:
```python
from juku.scaffold import scaffold_course
```
Add the command (place it after the `register` command):
```python
@app.command()
def scaffold(
    slug: str,
    title: str = typer.Option(...),
    domain: str = typer.Option(..., help="theory, software, or other"),
    courses_dir: Path = typer.Option(Path("courses")),
) -> None:
    """
    Create the empty course directory skeleton for a new course.
    """
    try:
        course_dir = scaffold_course(
            courses_dir,
            slug,
            title,
            DomainType(domain),
            datetime.date.today(),
        )
        typer.echo(f"scaffolded {course_dir}")
    except (JukuError, ValueError, OSError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
```
(`DomainType("bogus")` raises `ValueError`; an existing dir raises `FileExistsError` (an `OSError`). Both are caught here and become exit-1. `datetime`, `Path`, `typer`, `DomainType`, and `JukuError` are already imported in `cli.py`.)

- [ ] **Step 8: Run the CLI scaffold tests and full suite**

Run:
```bash
conda run -n juku pytest tests/test_cli.py -k scaffold -v
conda run -n juku pytest -v
conda run -n juku ruff format src/ tests/
conda run -n juku ruff check src/ tests/
```
Expected: all PASS; Ruff clean.

- [ ] **Step 9: Commit**

```bash
git add src/juku/scaffold.py src/juku/cli.py tests/test_scaffold.py tests/test_cli.py
git commit -m "feat: add scaffold command for new course skeletons"
```

---

### Task 3: Author the `learn-create` skill (main session, via writing-skills)

**Files:**
- Create: `.claude/skills/learn-create/SKILL.md`
- Create: `.claude/skills/learn-create/references/templates.md`

**This task is not pure-code TDD.** Run it in the main session using the `superpowers:writing-skills` skill. There is no unit test for prompt content; validation is the structural checklist below plus the Task 4 pilot.

- [ ] **Step 1: Invoke `superpowers:writing-skills`** and follow it to author a project skill at `.claude/skills/learn-create/`.

- [ ] **Step 2: Write `SKILL.md`** with YAML frontmatter:
  - `name: learn-create`
  - `description:` must trigger on natural-language course-creation requests — e.g. "Use when the user wants to create/build a new learning course or start learning a new topic from scratch (\"build me a course on X\", \"I want to learn Y\", \"teach me Z from the basics\")."

  And a body that encodes the spec workflow exactly:
  1. **Scope interview** — ask: topic, prior knowledge, depth target (default expert), and confirm domain (theory/software/mixed, auto-detected).
  2. **Research pass** — use WebSearch/WebFetch for current best practices, latest versions/APIs, canonical resources, pitfalls. Record `freshness_date` (today) and a sources list.
  3. **Curriculum synthesis + APPROVAL CHECKPOINT** — present the module -> lesson -> concept outline; the user adds/cuts/reorders; do NOT generate heavy content until the user explicitly approves. This is a hard gate.
  4. **Scaffold** — run `juku scaffold <slug> --title <title> --domain <domain>` to create the directory skeleton.
  5. **Generate** — for ALL modules: per-concept mastery rubrics + curated resources in each module's `concepts.md`. For Module 1 ONLY: fleshed-out `lesson.md` + runnable `assignments/<concept-key>/{README.md, starter.py, test_solution.py}`. Generate `environment.yml` (software). Seed/extend `learner-notes.md`. Write `manifest.json` (Slice 1 contract: slug/title/domain/freshness_date/concepts[{key,title,order_index}], order_index a global 1..N sequence across modules).
  6. **Register** — run `juku register courses/<slug>/manifest.json`; then offer (do not force) `conda env create -f courses/<slug>/env/environment.yml`.
  - Document the generation tiers explicitly (all-modules rubrics, Module 1 fleshed, later modules deferred to `/study` JIT). Document that the user only ever talks naturally; the skill runs `juku` itself.

- [ ] **Step 3: Write `references/templates.md`** with concrete templates the skill fills:
  - **concepts.md** entry: a concept heading, a 2-4 sentence explanation pointer, a **Mastery rubric** (explicit, checkable criteria for "mastered"), and **Resources** (curated links).
  - **assignment** layout: `README.md` (task statement + acceptance criteria), `starter.py` (skeleton with TODOs), `test_solution.py` (hidden pytest validator the learner's solution must pass).
  - **manifest.json** example matching the Slice 1 contract.

- [ ] **Step 4: Structural validation checklist** (verify by reading the files):
  - Frontmatter parses (name + description present); description contains natural-language triggers.
  - The 6 workflow steps are present and ordered; the curriculum approval checkpoint is explicit and mandatory.
  - The skill references the real CLI commands (`juku scaffold`, `juku register`) with correct flags as built in Tasks 1-2.
  - The file layout the skill produces matches the spec exactly (course.md/curriculum.md/learner-notes.md/manifest.json/env/modules).
  - No instruction tells the skill to compute scheduling or hand-edit the DB (that is the CLI's job).

- [ ] **Step 5: Commit**

```bash
git add .claude/skills/learn-create/
git commit -m "feat: add learn-create course-generation skill"
```

---

### Task 4: Pilot validation — generate the `basic-python` course (main session, with the user)

**Files:**
- Create: `courses/basic-python/**`

**This task is interactive and runs in the main session with the user** (the curriculum approval checkpoint requires the user). It is the end-to-end integration test for the skill.

- [ ] **Step 1: Run the `learn-create` skill** for the topic "Basic Python" (lists, tuples, loops, standard library, etc.), depth = solid fundamentals. Conduct the scope interview, research pass, and present the curriculum outline.

- [ ] **Step 2: Get the user's curriculum approval** (add/cut/reorder as they wish). Do not proceed to generation until approved.

- [ ] **Step 3: Generate** the course: scaffold, all-modules rubrics + resources, fleshed-out Module 1 (lessons + runnable assignments with `test_solution.py` validators), `environment.yml`, seeded `learner-notes.md`, and `manifest.json`.

- [ ] **Step 4: Register and verify** — the skill runs `juku register courses/basic-python/manifest.json`. Then confirm:
```bash
conda run -n juku juku status basic-python
conda run -n juku juku next basic-python
```
Expected: `status` lists the concepts (all `not_started`); `next` returns the first concept's key.

- [ ] **Step 5: Verify Module 1 assignments actually run** — for at least one Module 1 assignment, confirm `test_solution.py` runs against a correct reference solution and passes (and fails against the starter). Use the course env or the `juku` env as appropriate.

- [ ] **Step 6: Commit the pilot course**

```bash
git add courses/basic-python/
git commit -m "feat: add Basic Python pilot course (learn-create validation)"
```

Note: `.juku/state.db` is committed per the project design — after registering, also `git add -f .juku/state.db` if a global gitignore would exclude it, and commit it (or include it in the commit above).

---

## Notes

- Tasks 1-2 are autonomous TDD (subagent-friendly). Tasks 3-4 run in the main session: Task 3 uses writing-skills (judgment, not testable); Task 4 needs the user's curriculum approval and produces real generated content.
- The skill shells out to the real `juku` binary (fixed in the FSRS slice via the `click` pin), not `CliRunner`.
- `order_index` is a global 1..N sequence across all modules; `_validate_concepts` enforces uniqueness/positivity so the hard gate is well defined.
- The `juku register` manifest is the contract `/study` (Slice 3) relies on; this slice does not touch grading/scheduling.
