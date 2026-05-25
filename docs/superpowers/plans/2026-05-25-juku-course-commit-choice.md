# Committed vs Local Courses Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax. Tasks 1-2 are TDD/subagent-friendly. Task 3 edits the learn-create skill (doc).

**Goal:** Let each course be committed (`courses/` + `.juku/state.db`) or local-only (`local/` + gitignored `.juku/local.db`), with `learn-create` asking and routing accordingly.

**Architecture:** A second, gitignored SQLite DB holds local-course state. The CLI gains a `--local` flag (per-course commands) that selects it; `--db` still overrides. `due` scans both stores and merges. `learn-create` asks the scope question and routes content dir + registration.

**Tech Stack:** Python 3.12, Typer, sqlite3, pytest, Ruff.

**Status:** SUPERSEDED (2026-05-25) — implemented then reverted. The project now
keeps all courses/progress private (gitignored) and commits only the engine; the
per-course commit choice was dropped. See
`docs/superpowers/specs/2026-05-25-juku-private-courses-decision.md`.

**Spec:** `docs/superpowers/specs/2026-05-25-juku-course-commit-choice-design.md`

---

### Task 1: `LOCAL_DB_PATH` constant + gitignore

**Files:**
- Modify: `src/juku/constants.py`
- Modify: `.gitignore`

- [ ] **Step 1: Add the constant**

In `src/juku/constants.py`, add below `DEFAULT_DB_PATH`:
```python
LOCAL_DB_PATH = Path(".juku") / "local.db"
```

- [ ] **Step 2: Verify**

Run: `conda run -n juku python -c "from juku.constants import LOCAL_DB_PATH; print(LOCAL_DB_PATH)"`
Expected: prints `.juku/local.db`

- [ ] **Step 3: Update `.gitignore`**

Append these lines to `.gitignore` (keep the existing entries and the note that
`.juku/state.db` is intentionally tracked):
```
# Local-only courses and their state are never committed
/local/
.juku/local.db
```

- [ ] **Step 4: Verify ignore rules**

Run:
```bash
git check-ignore -v local/foo/course.md .juku/local.db || echo "NOT IGNORED"
git check-ignore .juku/state.db && echo "STATE IGNORED (BAD)" || echo "state.db tracked (good)"
```
Expected: `local/...` and `.juku/local.db` are reported as ignored; `.juku/state.db` is NOT ignored ("state.db tracked (good)").

- [ ] **Step 5: Commit**

```bash
git add src/juku/constants.py .gitignore
git commit -m "feat: add local DB path and gitignore local courses"
```

---

### Task 2: CLI `--local` routing and dual-store `due`

**Files:**
- Modify: `src/juku/cli.py`
- Test: `tests/test_cli.py`

Add a `_resolve_db` helper, a `--local` flag on `register`/`status`/`next`/`grade`/`reset`, and make `due` scan both standard DBs and merge. `--db` always overrides.

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_cli.py` (module already has `import json`, `from pathlib import Path`, `runner`, `app`, `MANIFEST`, `_write_manifest`):
```python
def _write_named_manifest(tmp_path: Path, slug: str) -> Path:
    path = tmp_path / f"{slug}.json"
    path.write_text(
        json.dumps(
            {
                "slug": slug,
                "title": slug.title(),
                "domain": "software",
                "freshness_date": "2026-05-24",
                "concepts": [
                    {"key": "c1", "title": "C1", "order_index": 1},
                ],
            }
        )
    )
    return path


def test_register_local_uses_local_db(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    result = runner.invoke(app, ["register", str(manifest), "--local"])
    assert result.exit_code == 0
    assert (tmp_path / ".juku" / "local.db").exists()
    assert not (tmp_path / ".juku" / "state.db").exists()
    # The local course is visible with --local and absent from the committed store.
    seen_local = runner.invoke(app, ["status", "pytorch", "--local"])
    assert seen_local.exit_code == 0
    assert "tensors.creation" in seen_local.stdout
    seen_committed = runner.invoke(app, ["status", "pytorch"])
    assert seen_committed.exit_code == 1


def test_db_overrides_local(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    explicit = tmp_path / "explicit.db"
    manifest = _write_manifest(tmp_path)
    result = runner.invoke(
        app, ["register", str(manifest), "--local", "--db", str(explicit)]
    )
    assert result.exit_code == 0
    assert explicit.exists()
    assert not (tmp_path / ".juku" / "local.db").exists()


def test_due_merges_committed_and_local(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    committed = _write_named_manifest(tmp_path, "committedcourse")
    local = _write_named_manifest(tmp_path, "localcourse")
    runner.invoke(app, ["register", str(committed)])
    runner.invoke(app, ["register", str(local), "--local"])
    runner.invoke(
        app,
        ["grade", "committedcourse", "c1", "--rating", "good", "--now",
         "2026-05-24T12:00:00+00:00"],
    )
    runner.invoke(
        app,
        ["grade", "localcourse", "c1", "--rating", "good", "--local", "--now",
         "2026-05-24T12:00:00+00:00"],
    )
    out = runner.invoke(app, ["due", "--now", "2036-01-01T00:00:00+00:00"]).stdout
    assert "committedcourse:c1" in out
    assert "localcourse:c1" in out


def test_due_does_not_create_missing_local_db(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest)])  # committed only
    runner.invoke(app, ["due", "--now", "2036-01-01T00:00:00+00:00"])
    assert not (tmp_path / ".juku" / "local.db").exists()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `conda run -n juku pytest tests/test_cli.py -k "local or due_merges or db_overrides" -v`
Expected: FAIL (`--local` not recognized; `due` only reads one DB)

- [ ] **Step 3: Add imports and the resolver to `cli.py`**

Change the constants import line:
```python
from juku.constants import DEFAULT_DB_PATH, LOCAL_DB_PATH
```
Change the models import line to include `ConceptState`:
```python
from juku.models import Concept, ConceptState, CourseMeta
```
Add this helper after `_store`:
```python
def _resolve_db(db: Path | None, local: bool) -> Path:
    """
    Pick the state DB: an explicit --db wins, else the local or committed store.
    """
    if db is not None:
        return db
    return LOCAL_DB_PATH if local else DEFAULT_DB_PATH
```

- [ ] **Step 4: Add `--local` to the per-course commands**

For each of `register`, `status`, `next`, `grade`, `reset`: change the `db` option
to default `None` and add a `local` flag, then resolve. Concretely, replace each
command's signature `db` line and the `store = _store(db)` line.

`register`:
```python
@app.command()
def register(
    manifest: Path,
    db: Path | None = typer.Option(None),
    local: bool = typer.Option(False, "--local"),
) -> None:
    """
    Register a course and its concepts from a JSON manifest.
    """
    store = _store(_resolve_db(db, local))
```
`status`:
```python
@app.command()
def status(
    course: str,
    db: Path | None = typer.Option(None),
    local: bool = typer.Option(False, "--local"),
) -> None:
    """
    Print the mastery status of every concept in a course.
    """
    store = _store(_resolve_db(db, local))
```
`next`:
```python
@app.command()
def next(
    course: str,
    db: Path | None = typer.Option(None),
    local: bool = typer.Option(False, "--local"),
) -> None:
    """
    Print the next unmastered concept for a course.
    """
    store = _store(_resolve_db(db, local))
```
`grade`:
```python
@app.command()
def grade(
    course: str,
    concept: str,
    rating: str = typer.Option(..., help="again, hard, good, or easy"),
    db: Path | None = typer.Option(None),
    local: bool = typer.Option(False, "--local"),
    now: str | None = typer.Option(None),
) -> None:
    """
    Record a review outcome for a concept.
    """
    store = _store(_resolve_db(db, local))
```
`reset`:
```python
@app.command()
def reset(
    course: str | None = typer.Option(None),
    from_concept: str | None = typer.Option(None),
    db: Path | None = typer.Option(None),
    local: bool = typer.Option(False, "--local"),
) -> None:
    """
    Reset learning state at system, course, or concept scope.
    """
    store = _store(_resolve_db(db, local))
```
(Leave the rest of each command body — the `try/except (JukuError, ValueError)/finally:
store.close()` — unchanged.)

- [ ] **Step 5: Rewrite the `due` command to merge both stores**

Replace the whole `due` command with:
```python
@app.command()
def due(
    db: Path | None = typer.Option(None),
    now: str | None = typer.Option(None),
) -> None:
    """
    Print all concepts due for review on or before now, across all stores.

    With no --db, scans both the committed and local stores (whichever exist on
    disk) and merges. An explicit --db queries only that store.
    """
    now_dt = _parse_now(now)
    if db is not None:
        db_paths = [db]
    else:
        db_paths = [p for p in (DEFAULT_DB_PATH, LOCAL_DB_PATH) if p.exists()]
    states: list[ConceptState] = []
    try:
        for path in db_paths:
            store = _store(path)
            try:
                states.extend(store.due_concepts(now_dt))
            finally:
                store.close()
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    for state in sorted(states, key=lambda s: s.schedule.due):
        typer.echo(f"{state.concept.course_slug}:{state.concept.key}")
```
(`due` no longer opens a store up front, so it has no outer `finally`; each store is
closed in the loop. It does not create a missing `local.db` because non-explicit
paths are filtered by `.exists()`.)

- [ ] **Step 6: Run the new tests and full suite**

Run:
```bash
conda run -n juku pytest tests/test_cli.py -v
conda run -n juku pytest -v
conda run -n juku ruff format src/ tests/
conda run -n juku ruff check src/ tests/
```
Expected: all PASS; Ruff clean.

- [ ] **Step 7: Real-binary smoke test**

Run:
```bash
cd /tmp && rm -rf jcl && mkdir jcl && cd jcl
printf '{"slug":"loc","title":"Loc","domain":"software","freshness_date":"2026-05-25","concepts":[{"key":"a","title":"A","order_index":1}]}' > loc.json
conda run -n juku juku register loc.json --local
test -f .juku/local.db && echo "local.db created" || echo "MISSING local.db"
test ! -f .juku/state.db && echo "state.db absent (good)" || echo "state.db unexpectedly present"
conda run -n juku juku status loc --local
conda run -n juku juku grade loc a --rating good --local --now 2026-05-25T00:00:00+00:00
conda run -n juku juku due --now 2036-01-01T00:00:00+00:00
cd /tmp && rm -rf jcl
```
Expected: `local.db created`, `state.db absent (good)`, status lists concept `a`, grade prints `a: mastered`, due prints `loc:a`.

- [ ] **Step 8: Commit**

```bash
git add src/juku/cli.py tests/test_cli.py
git commit -m "feat: --local store routing and dual-store due"
```

---

### Task 3: `learn-create` asks commit-vs-local and routes

**Files:**
- Modify: `.claude/skills/learn-create/SKILL.md`

This edits the skill document (no unit test; validated by the pilot).

- [ ] **Step 1: Add the scope question to the workflow**

In `.claude/skills/learn-create/SKILL.md`, in Step 1 (Scope interview), add the
commit-vs-local question. Update Step 1 to also ask: *"Should this course be
committed to your repo, or kept local-only?"* Capture the answer as `<scope>`
(committed or local).

- [ ] **Step 2: Route scaffold and register by scope**

Update Step 4 (Scaffold) and Step 6 (Register) so they branch on scope:
- Committed: `juku scaffold <slug> --title "<title>" --domain <domain>` (default
  `courses/`), and `juku register courses/<slug>/manifest.json`.
- Local-only: `juku scaffold <slug> --title "<title>" --domain <domain> --courses-dir local`,
  and `juku register local/<slug>/manifest.json --local`.

Document that all files then live under `courses/<slug>/` or `local/<slug>/`
respectively, and that `/study` will pass `--local` for local courses.

- [ ] **Step 3: Verify the skill reads coherently**

Re-read SKILL.md: the scope question is in Step 1; scaffold/register branch on it;
the file-layout section notes the root is `courses/<slug>/` or `local/<slug>/`.

- [ ] **Step 4: Commit**

```bash
git add .claude/skills/learn-create/
git commit -m "feat: learn-create asks commit-vs-local and routes accordingly"
```

---

## Notes

- `--db` always overrides `--local` (precedence: `--db` > `--local` > default).
- `due` filters non-explicit DB paths by `.exists()` so it never creates an empty
  `local.db`.
- Tests use `monkeypatch.chdir(tmp_path)` so the relative `.juku/` paths resolve under
  the temp dir and never touch the real repo state.
- The committed store (`.juku/state.db`) stays tracked; only `local/` and
  `.juku/local.db` are gitignored.
