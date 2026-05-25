# /study Skill (Slice 3) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax. Tasks 1-2 are package TDD (subagent-friendly). Tasks 3-6 author/update skills + a validation run (main-session/judgement, not pure-code TDD).

**Goal:** Build the `/study` teaching skill — the unforgiving tutor that delivers HTML lessons, runs the mastery gauntlet, validates assignments language-agnostically, grades via FSRS, and surfaces focused-recall reviews — on top of a prerequisite-graph progression model.

**Architecture:** A backend phase (3-pre) replaces linear ordering with a prerequisite graph in the `juku` package. Then the `study` skill (3a core loop, 3b adaptive JIT generation, 3c polish) orchestrates teaching + the existing CLI + agent-owned toolchain. All on the `slice-3-study` branch; merged when complete.

**Tech Stack:** Python 3.12, attrs, Typer, sqlite3, pytest, Ruff; Claude Code skill (Markdown + HTML output). Builds on merged Slices 1-2 + FSRS.

**Spec:** `docs/superpowers/specs/2026-05-25-juku-study-skill-design.md`
**Constitution:** `docs/juku-constitution.md` (binding).

---

## File Structure

- `src/juku/store.py` — add `concept_prerequisites` table; `register_course` gains a `prerequisites` arg + inserts edges; add `_prerequisites_map` + `available_concepts`; redefine `next_unmastered`.
- `src/juku/cli.py` — `_load_manifest` parses `prerequisites`; add `_validate_prerequisites`; `register` passes prereqs; add `available` command.
- `tests/test_store_prerequisites.py` (new), `tests/test_cli.py` (additions).
- `.claude/skills/learn-create/SKILL.md` + `references/templates.md` — emit `prerequisites` + `check.json`.
- `.claude/skills/study/SKILL.md` (+ `references/`) — the new skill.

---

### Task 1: Prerequisite graph in the store

**Files:**
- Modify: `src/juku/store.py`
- Test: `tests/test_store_prerequisites.py`

- [ ] **Step 1: Write the failing tests**

`tests/test_store_prerequisites.py`:
```python
import datetime

from juku.enums import DomainType, Rating
from juku.models import Concept, CourseMeta
from juku.store import Store

NOW = datetime.datetime(2026, 5, 25, 12, 0, 0, tzinfo=datetime.UTC)
META = CourseMeta(
    slug="c",
    title="C",
    domain=DomainType.SOFTWARE,
    created_at=datetime.date(2026, 5, 25),
    freshness_date=datetime.date(2026, 5, 25),
)
CONCEPTS = [
    Concept(course_slug="c", key="a", title="A", order_index=1),
    Concept(course_slug="c", key="b", title="B", order_index=2),
    Concept(course_slug="c", key="cc", title="CC", order_index=3),
]
# b requires a; cc requires b.
PREREQS = {"a": [], "b": ["a"], "cc": ["b"]}


def _store(tmp_path):
    store = Store(tmp_path / "state.db")
    store.init_schema()
    store.register_course(META, CONCEPTS, PREREQS)
    return store


def test_only_roots_available_initially(tmp_path):
    store = _store(tmp_path)
    assert [c.key for c in store.available_concepts("c")] == ["a"]
    assert store.next_unmastered("c").key == "a"
    store.close()


def test_mastering_unlocks_dependents(tmp_path):
    store = _store(tmp_path)
    store.grade("c", "a", Rating.GOOD, NOW)
    assert [c.key for c in store.available_concepts("c")] == ["b"]
    store.grade("c", "b", Rating.GOOD, NOW)
    assert [c.key for c in store.available_concepts("c")] == ["cc"]
    store.close()


def test_all_mastered_none_available(tmp_path):
    store = _store(tmp_path)
    for key in ("a", "b", "cc"):
        store.grade("c", key, Rating.GOOD, NOW)
    assert store.available_concepts("c") == []
    assert store.next_unmastered("c") is None
    store.close()


def test_no_prerequisites_all_roots(tmp_path):
    store = Store(tmp_path / "s2.db")
    store.init_schema()
    store.register_course(META, CONCEPTS)  # prerequisites omitted
    assert {c.key for c in store.available_concepts("c")} == {"a", "b", "cc"}
    store.close()
```

- [ ] **Step 2: Run to verify it fails**

Run: `conda run -n juku pytest tests/test_store_prerequisites.py -v`
Expected: FAIL (`register_course` takes no `prerequisites`; no `available_concepts`).

- [ ] **Step 3: Implement in `src/juku/store.py`**

(a) Add the table to the `_SCHEMA` string (after `concept_state`):
```sql
CREATE TABLE IF NOT EXISTS concept_prerequisites (
    concept_id INTEGER NOT NULL REFERENCES concepts(id),
    prereq_concept_id INTEGER NOT NULL REFERENCES concepts(id),
    PRIMARY KEY (concept_id, prereq_concept_id)
);
```

(b) Change `register_course` to accept and insert prerequisites. Replace the method with:
```python
    def register_course(
        self,
        meta: CourseMeta,
        concepts: list[Concept],
        prerequisites: dict[str, list[str]] | None = None,
    ) -> None:
        """
        Insert a course, its concepts, initial state, and prerequisite edges.
        """
        prerequisites = prerequisites or {}
        existing = self._conn.execute(
            "SELECT 1 FROM courses WHERE slug = ?", (meta.slug,)
        ).fetchone()
        if existing is not None:
            raise DuplicateCourseError(meta.slug)

        with self._conn:
            cursor = self._conn.execute(
                "INSERT INTO courses (slug, title, domain, created_at, freshness_date) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    meta.slug,
                    meta.title,
                    meta.domain.value,
                    meta.created_at.isoformat(),
                    meta.freshness_date.isoformat(),
                ),
            )
            course_id = cursor.lastrowid
            key_to_id: dict[str, int] = {}
            for concept in concepts:
                concept_cursor = self._conn.execute(
                    "INSERT INTO concepts (course_id, key, title, order_index) "
                    "VALUES (?, ?, ?, ?)",
                    (course_id, concept.key, concept.title, concept.order_index),
                )
                key_to_id[concept.key] = concept_cursor.lastrowid
                self._conn.execute(
                    "INSERT INTO concept_state "
                    "(concept_id, status, attempts, stability, difficulty, due, "
                    "last_review, fsrs_state, step) "
                    "VALUES (?, ?, 0, NULL, NULL, NULL, NULL, NULL, NULL)",
                    (concept_cursor.lastrowid, MasteryStatus.NOT_STARTED.value),
                )
            for key, prereq_keys in prerequisites.items():
                for prereq_key in prereq_keys:
                    self._conn.execute(
                        "INSERT INTO concept_prerequisites "
                        "(concept_id, prereq_concept_id) VALUES (?, ?)",
                        (key_to_id[key], key_to_id[prereq_key]),
                    )
```

(c) Add the prerequisite map + availability methods, and redefine `next_unmastered`. Replace the existing `next_unmastered` with these:
```python
    def _prerequisites_map(self, course_slug: str) -> dict[str, set[str]]:
        """
        Return each concept key mapped to the set of its prerequisite keys.
        """
        course_id = self._course_id(course_slug)
        rows = self._conn.execute(
            "SELECT child.key AS ckey, parent.key AS pkey "
            "FROM concept_prerequisites cp "
            "JOIN concepts child ON child.id = cp.concept_id "
            "JOIN concepts parent ON parent.id = cp.prereq_concept_id "
            "WHERE child.course_id = ?",
            (course_id,),
        ).fetchall()
        result: dict[str, set[str]] = {}
        for row in rows:
            result.setdefault(row["ckey"], set()).add(row["pkey"])
        return result

    def available_concepts(self, course_slug: str) -> list[Concept]:
        """
        Return unmastered concepts whose prerequisites are all mastered,
        ordered by order_index.
        """
        states = self.concept_states(course_slug)
        mastered = {
            s.concept.key for s in states if s.status is MasteryStatus.MASTERED
        }
        prereqs = self._prerequisites_map(course_slug)
        return [
            s.concept
            for s in states
            if s.status is not MasteryStatus.MASTERED
            and prereqs.get(s.concept.key, set()) <= mastered
        ]

    def next_unmastered(self, course_slug: str) -> Concept | None:
        """
        Return the first available concept by order_index, or None.
        """
        available = self.available_concepts(course_slug)
        return available[0] if available else None
```

- [ ] **Step 4: Run to verify pass**

Run: `conda run -n juku pytest tests/test_store_prerequisites.py -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Full suite + ruff**

Run: `conda run -n juku pytest -q && conda run -n juku ruff format src/ tests/ && conda run -n juku ruff check src/ tests/`
Expected: all pass (existing `next_unmastered` tests still pass — with no prerequisites every concept is a root, so behavior is unchanged), ruff clean.

- [ ] **Step 6: Commit**

```bash
git add src/juku/store.py tests/test_store_prerequisites.py
git commit -m "feat: prerequisite-graph progression in the store"
```

---

### Task 2: Manifest prerequisites + validation + `juku available`

**Files:**
- Modify: `src/juku/cli.py`
- Test: `tests/test_cli.py`

- [ ] **Step 1: Write the failing tests** (append to `tests/test_cli.py`)

```python
def _manifest_with_prereqs(tmp_path: Path, concepts: list) -> Path:
    path = tmp_path / "pre.json"
    path.write_text(
        json.dumps(
            {
                "slug": "pre",
                "title": "Pre",
                "domain": "software",
                "freshness_date": "2026-05-25",
                "concepts": concepts,
            }
        )
    )
    return path


def test_register_with_prerequisites_and_available(tmp_path):
    db = tmp_path / "state.db"
    manifest = _manifest_with_prereqs(
        tmp_path,
        [
            {"key": "a", "title": "A", "order_index": 1, "prerequisites": []},
            {"key": "b", "title": "B", "order_index": 2, "prerequisites": ["a"]},
        ],
    )
    assert runner.invoke(app, ["register", str(manifest), "--db", str(db)]).exit_code == 0
    out = runner.invoke(app, ["available", "pre", "--db", str(db)]).stdout
    assert "a" in out and "b" not in out.split()
    nxt = runner.invoke(app, ["next", "pre", "--db", str(db)]).stdout
    assert nxt.strip() == "a"


def test_register_unknown_prerequisite_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _manifest_with_prereqs(
        tmp_path, [{"key": "a", "title": "A", "order_index": 1, "prerequisites": ["zzz"]}]
    )
    assert runner.invoke(app, ["register", str(manifest), "--db", str(db)]).exit_code == 1


def test_register_self_prerequisite_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _manifest_with_prereqs(
        tmp_path, [{"key": "a", "title": "A", "order_index": 1, "prerequisites": ["a"]}]
    )
    assert runner.invoke(app, ["register", str(manifest), "--db", str(db)]).exit_code == 1


def test_register_cyclic_prerequisites_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _manifest_with_prereqs(
        tmp_path,
        [
            {"key": "a", "title": "A", "order_index": 1, "prerequisites": ["b"]},
            {"key": "b", "title": "B", "order_index": 2, "prerequisites": ["a"]},
        ],
    )
    assert runner.invoke(app, ["register", str(manifest), "--db", str(db)]).exit_code == 1
```

- [ ] **Step 2: Run to verify fail**

Run: `conda run -n juku pytest tests/test_cli.py -k "prerequisite or available" -v`
Expected: FAIL (no `available` command; prereqs not parsed/validated).

- [ ] **Step 3: Edit `src/juku/cli.py`**

(a) Add `_validate_prerequisites` after `_validate_concepts`:
```python
def _validate_prerequisites(
    concepts: list[Concept], prerequisites: dict[str, list[str]]
) -> None:
    """
    Validate the prerequisite graph: known keys, no self-loops, acyclic.
    """
    keys = {c.key for c in concepts}
    for key, prereq_keys in prerequisites.items():
        for prereq_key in prereq_keys:
            if prereq_key == key:
                raise ManifestError(f"concept '{key}' lists itself as a prerequisite")
            if prereq_key not in keys:
                raise ManifestError(f"unknown prerequisite key '{prereq_key}'")

    graph = {c.key: list(prerequisites.get(c.key, [])) for c in concepts}
    visiting: set[str] = set()
    done: set[str] = set()

    def _walk(node: str) -> None:
        visiting.add(node)
        for nbr in graph.get(node, []):
            if nbr in visiting:
                raise ManifestError("prerequisite graph has a cycle")
            if nbr not in done:
                _walk(nbr)
        visiting.discard(node)
        done.add(node)

    for concept_key in graph:
        if concept_key not in done:
            _walk(concept_key)
```

(b) Change `_load_manifest` to parse + validate prerequisites and return them. Replace its body's tail (the concepts build + return) so it becomes:
```python
        concepts = [
            Concept(
                course_slug=slug,
                key=item["key"],
                title=item["title"],
                order_index=item["order_index"],
            )
            for item in data["concepts"]
        ]
        prerequisites = {
            item["key"]: list(item.get("prerequisites", []))
            for item in data["concepts"]
        }
    except (KeyError, ValueError, OSError) as exc:
        raise ManifestError(str(exc)) from exc
    _validate_concepts(concepts)
    _validate_prerequisites(concepts, prerequisites)
    return meta, concepts, prerequisites
```
And update the function's return type annotation to
`tuple[CourseMeta, list[Concept], dict[str, list[str]]]`.

(c) Update the `register` command body to unpack three values and pass prereqs:
```python
        meta, concepts, prerequisites = _load_manifest(manifest)
        store.register_course(meta, concepts, prerequisites)
```

(d) Add the `available` command (after `next`):
```python
@app.command()
def available(
    course: str,
    db: Path = typer.Option(DEFAULT_DB_PATH),
) -> None:
    """
    Print the concepts whose prerequisites are all mastered.
    """
    store = _store(db)
    try:
        for concept in store.available_concepts(course):
            typer.echo(concept.key)
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()
```

- [ ] **Step 4: Run to verify pass**

Run: `conda run -n juku pytest tests/test_cli.py -v`
Expected: PASS (existing CLI tests still pass — `_load_manifest` now returns 3 values, and the `register` command is the only caller).

- [ ] **Step 5: Full suite + ruff + binary smoke**

Run:
```bash
conda run -n juku pytest -q
conda run -n juku ruff format src/ tests/ && conda run -n juku ruff check src/ tests/
conda run -n juku juku available --help >/dev/null && echo OK
```
Expected: all pass; ruff clean; `available` command exists.

- [ ] **Step 6: Commit**

```bash
git add src/juku/cli.py tests/test_cli.py
git commit -m "feat: manifest prerequisites, graph validation, juku available"
```

---

### Task 3: learn-create emits prerequisites + check.json

**Files:**
- Modify: `.claude/skills/learn-create/SKILL.md`, `.claude/skills/learn-create/references/templates.md`

Doc-only (no unit test). Update the skill so generated courses use the prerequisite graph and declared, language-agnostic validation.

- [ ] **Step 1: Update `references/templates.md`**
  - In the `manifest.json` example, add `"prerequisites": ["<key>", ...]` to each concept (root concepts use `[]`). Note: keys must reference concepts in the same course; the graph must be acyclic; `order_index` stays topologically consistent (a prerequisite has a lower `order_index`).
  - Add a **`check.json`** template in the assignment section:
    ```json
    {
      "language": "python",
      "env": "conda:juku-<slug>",
      "check": "python -m pytest -q test_solution.py",
      "cleanup": []
    }
    ```
    Document: `env` is the isolated environment (`conda:<name>`, a build-dir scheme for compiled languages, or `none`); `check` is the language-appropriate command run in the assignment dir (exit 0 = pass); `cleanup` lists transient artifacts to delete after each run. Give one non-Python example (e.g. Rust: `"check": "cargo test"`).

- [ ] **Step 2: Update `SKILL.md`**
  - In Step 3 (curriculum) note the curriculum is a **prerequisite DAG**: each concept declares what it builds on; `order_index` stays topologically consistent.
  - In Step 5, when writing `manifest.json`, include each concept's `prerequisites`. When writing a software assignment, also write its `check.json` (declared, language-appropriate validation) next to `starter.py`/`test_solution.py`.
  - In the file-layout block, add `check.json` under each assignment dir.

- [ ] **Step 3: Sanity check** — re-read both files: manifest example has `prerequisites`; assignment section has `check.json` with a non-Python example; SKILL.md Step 5 instructs emitting both.

- [ ] **Step 4: Commit**

```bash
git add .claude/skills/learn-create/
git commit -m "feat: learn-create emits prerequisites and check.json"
```

---

### Task 4: Author the `study` skill — core loop (3a)

**Files:**
- Create: `.claude/skills/study/SKILL.md` (+ `references/` if needed)

Use `superpowers:writing-skills`. Not pure-code TDD; validate by cold-read (Task 6) and the pilot run.

- [ ] **Step 1: Invoke `superpowers:writing-skills`** and author a project skill at `.claude/skills/study/`.

- [ ] **Step 2: Write `SKILL.md`** with frontmatter:
  - `name: study`
  - `description:` triggers ONLY (no workflow summary) — e.g. "Use when the user wants to study, learn, practice, be quizzed/grilled, do a review, or continue an existing juku course (\"teach me\", \"let's study\", \"quiz me\", \"what's due\", \"continue where we left off\"). NOT for creating a new course (that's learn-create)."

  Body encodes (per the spec + Constitution — reference `docs/juku-constitution.md` as REQUIRED BACKGROUND):
  1. **Session entry:** run `juku due` (focused-recall reviews first), then `juku available <course>` / `juku next <course>`; offer the available concepts and let the user pick; never offer a concept with unmet prerequisites.
  2. **Mastery loop per concept:** open the concept's `lesson.html` via `xdg-open` (+ print path); run the gauntlet (Constitution §1-§6: escalating, multi-angle, repeated, no hints unless attempted, graded against the rubric in the module's `concepts.md`); accept modality-agnostic answers (software: code; theory: prose/ASCII/photo/dictated — state the options at the start of a theory grilling).
  3. **Assignments (software):** open `README.html`; the learner edits the starter in place; on "check it", read the assignment's `check.json`, ensure the isolated env exists (create per the course's env spec — §7, never ask the user), run the declared `check` command in the assignment dir, report pass/fail WITHOUT revealing the validator, then delete `cleanup` artifacts. Language-agnostic: obey `check.json`, never assume Python.
  4. **Grade:** only after surviving the gauntlet, assign an FSRS rating from performance and run `juku grade <course> <concept> --rating <again|hard|good|easy>` (again = not mastered/re-teach; hard = struggled; good = solid; easy = effortless).
  5. **Focused-recall reviews:** for due concepts, a few pointed hard retrieval questions → rating → `juku grade`; a weak answer is `again` (demotes).
  6. **learner-notes:** append misconceptions/what-clicked to `courses/<slug>/learner-notes.md`.

- [ ] **Step 3: Quick reference table** (the `juku` commands study uses: `due`, `available`, `next`, `status`, `grade`) and a **Common mistakes** section (giving hints, advancing on one answer, revealing the validator, assuming Python, asking the user to run build/setup, teaching in chat instead of opening the HTML).

- [ ] **Step 4: Commit**

```bash
git add .claude/skills/study/
git commit -m "feat: add study skill core mastery loop (3a)"
```

---

### Task 5: `study` skill — adaptive JIT generation (3b) + polish (3c)

**Files:**
- Modify: `.claude/skills/study/SKILL.md`

- [ ] **Step 1: Add a "Just-in-time generation (later modules)" section.** When the learner reaches a concept lacking `lesson.html`/assignment, generate them before teaching: produce the HTML lesson and (software) assignment + `check.json` per `learn-create`'s templates and the Constitution, adapting to `learner-notes.md` (qualitative struggles) and the store's structured signals (attempt counts, FSRS difficulty/stability via `juku status`). References must be WebFetch-verified (§9). Write files into the course dir, then proceed with the 3a loop.

- [ ] **Step 2: Add a "Reset / rewind & multi-course" section (3c).** The user can ask to reset or rewind; run `juku reset [--course X] [--from-concept K]` on their behalf (confirm first). Across multiple courses, `juku due` already spans all; for new learning, ask which course unless context makes it obvious. Clean up any course env/build artifacts the Constitution (§7) requires.

- [ ] **Step 3: Re-read** for coherence with 3a and the Constitution.

- [ ] **Step 4: Commit**

```bash
git add .claude/skills/study/
git commit -m "feat: study skill JIT generation and polish (3b, 3c)"
```

---

### Task 6: Validate end-to-end

**Files:** none committed (the pilot course is gitignored).

- [ ] **Step 1: Cold-read validation of the `study` skill.** Dispatch a subagent that reads ONLY `.claude/skills/study/SKILL.md` (+ `references/`) and `docs/juku-constitution.md` and reports whether the session flow, gauntlet, language-agnostic validation, grading, and reviews are followable; verifies the `juku` commands it references (`due`/`available`/`next`/`status`/`grade`) exist via `--help`; and flags gaps. Fix any gaps.

- [ ] **Step 2: Regenerate the pilot course with prerequisites + check.json.** In the gitignored `courses/python-lists-tuples-loops/`, update `manifest.json` so concepts declare prerequisites (e.g. `lists.indexing` requires `lists.creating`; tuples/loops modules depend on lists), re-`juku register` into a temp DB, and confirm `juku available <slug> --db <tmp>` reflects the graph (only roots first; mastering a root unlocks dependents via `juku grade`). Add a `check.json` to each Module-1 assignment.

- [ ] **Step 3: Validate a declared check command in isolation.** For one Module-1 assignment, create the course conda env from its `environment.yml`, run the `check.json` `check` command against a correct reference solution (passes) and the starter (fails), then clean up transient artifacts. Confirm the flow is language-agnostic (driven by `check.json`, not hardcoded).

- [ ] **Step 4: Full suite + ruff final check.**

Run: `conda run -n juku pytest -q && conda run -n juku ruff check src/ tests/`
Expected: all pass; ruff clean.

- [ ] **Step 5:** Report the slice complete and ready to merge (do not merge — the user merges).

---

## Notes

- 3-pre is backward-compatible: a manifest without `prerequisites` makes every concept a root (all available), so existing/legacy courses keep working.
- `order_index` survives as the deterministic suggested ordering + tiebreak within the available set.
- Nothing assumes Python: validation obeys each assignment's `check.json`; the bookkeeping CLI is execution-free.
- All learner data (`courses/`, `.juku/`) stays gitignored; the pilot is never committed.
