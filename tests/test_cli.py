import json
from pathlib import Path

from typer.testing import CliRunner

from juku.cli import app

runner = CliRunner()

MANIFEST = {
    "slug": "pytorch",
    "title": "PyTorch",
    "domain": "software",
    "freshness_date": "2026-05-24",
    "concepts": [
        {"key": "tensors.creation", "title": "Creating tensors", "order_index": 1},
        {"key": "tensors.broadcasting", "title": "Broadcasting", "order_index": 2},
    ],
}


def _write_manifest(tmp_path: Path) -> Path:
    path = tmp_path / "pytorch.json"
    path.write_text(json.dumps(MANIFEST))
    return path


def _write_named_manifest(tmp_path: Path, slug: str) -> Path:
    path = tmp_path / f"{slug}.json"
    path.write_text(
        json.dumps(
            {
                "slug": slug,
                "title": slug.title(),
                "domain": "software",
                "freshness_date": "2026-05-24",
                "concepts": [{"key": "c1", "title": "C1", "order_index": 1}],
            }
        )
    )
    return path


def test_register_and_status(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    result = runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    assert result.exit_code == 0
    status = runner.invoke(app, ["status", "pytorch", "--db", str(db)])
    assert status.exit_code == 0
    assert "tensors.creation" in status.stdout
    assert "not_started" in status.stdout


def test_next_grade_and_due(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])

    nxt = runner.invoke(app, ["next", "pytorch", "--db", str(db)])
    assert "tensors.creation" in nxt.stdout

    graded = runner.invoke(
        app,
        [
            "grade",
            "pytorch",
            "tensors.creation",
            "--rating",
            "good",
            "--db",
            str(db),
            "--now",
            "2026-05-24T12:00:00+00:00",
        ],
    )
    assert graded.exit_code == 0
    assert "mastered" in graded.stdout

    due = runner.invoke(
        app, ["due", "--db", str(db), "--now", "2036-05-24T12:00:00+00:00"]
    )
    assert "tensors.creation" in due.stdout


def test_reset_course(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    runner.invoke(
        app,
        ["grade", "pytorch", "tensors.creation", "--rating", "good", "--db", str(db)],
    )
    reset = runner.invoke(app, ["reset", "--course", "pytorch", "--db", str(db)])
    assert reset.exit_code == 0
    status = runner.invoke(app, ["status", "pytorch", "--db", str(db)])
    assert "mastered" not in status.stdout


def test_register_missing_manifest_file_exits_1(tmp_path):
    db = tmp_path / "state.db"
    missing = tmp_path / "does_not_exist.json"
    result = runner.invoke(app, ["register", str(missing), "--db", str(db)])
    assert result.exit_code == 1


def test_status_unknown_course_exits_1(tmp_path):
    db = tmp_path / "state.db"
    result = runner.invoke(app, ["status", "nope", "--db", str(db)])
    assert result.exit_code == 1


def test_grade_invalid_rating_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    result = runner.invoke(
        app,
        ["grade", "pytorch", "tensors.creation", "--rating", "bogus", "--db", str(db)],
    )
    assert result.exit_code == 1


def _write_bad_manifest(
    tmp_path: Path, concepts: list, domain: str = "software"
) -> Path:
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
    assert (
        runner.invoke(app, ["register", str(manifest), "--db", str(db)]).exit_code == 0
    )
    out = runner.invoke(app, ["available", "pre", "--db", str(db)]).stdout
    assert out.split() == ["a"]
    nxt = runner.invoke(app, ["next", "pre", "--db", str(db)]).stdout
    assert nxt.strip() == "a"


def test_register_unknown_prerequisite_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _manifest_with_prereqs(
        tmp_path,
        [{"key": "a", "title": "A", "order_index": 1, "prerequisites": ["zzz"]}],
    )
    assert (
        runner.invoke(app, ["register", str(manifest), "--db", str(db)]).exit_code == 1
    )


def test_register_self_prerequisite_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _manifest_with_prereqs(
        tmp_path, [{"key": "a", "title": "A", "order_index": 1, "prerequisites": ["a"]}]
    )
    assert (
        runner.invoke(app, ["register", str(manifest), "--db", str(db)]).exit_code == 1
    )


def test_register_cyclic_prerequisites_exits_1(tmp_path):
    db = tmp_path / "state.db"
    manifest = _manifest_with_prereqs(
        tmp_path,
        [
            {"key": "a", "title": "A", "order_index": 1, "prerequisites": ["b"]},
            {"key": "b", "title": "B", "order_index": 2, "prerequisites": ["a"]},
        ],
    )
    assert (
        runner.invoke(app, ["register", str(manifest), "--db", str(db)]).exit_code == 1
    )


def test_register_committed_uses_committed_db(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    result = runner.invoke(app, ["register", str(manifest), "--committed"])
    assert result.exit_code == 0
    assert (tmp_path / ".juku" / "committed.db").exists()
    assert not (tmp_path / ".juku" / "state.db").exists()

    seen_committed = runner.invoke(app, ["status", "pytorch", "--committed"])
    assert seen_committed.exit_code == 0
    assert "tensors.creation" in seen_committed.stdout

    seen_private = runner.invoke(app, ["status", "pytorch"])
    assert seen_private.exit_code == 1


def test_db_overrides_committed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    explicit = tmp_path / "explicit.db"
    manifest = _write_manifest(tmp_path)
    result = runner.invoke(
        app, ["register", str(manifest), "--committed", "--db", str(explicit)]
    )
    assert result.exit_code == 0
    assert explicit.exists()
    assert not (tmp_path / ".juku" / "committed.db").exists()


def test_due_merges_private_and_committed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    private = _write_named_manifest(tmp_path, "privatecourse")
    committed = _write_named_manifest(tmp_path, "committedcourse")
    runner.invoke(app, ["register", str(private)])
    runner.invoke(app, ["register", str(committed), "--committed"])
    runner.invoke(
        app,
        [
            "grade",
            "privatecourse",
            "c1",
            "--rating",
            "good",
            "--now",
            "2026-05-24T12:00:00+00:00",
        ],
    )
    runner.invoke(
        app,
        [
            "grade",
            "committedcourse",
            "c1",
            "--rating",
            "good",
            "--committed",
            "--now",
            "2026-05-24T12:00:00+00:00",
        ],
    )
    out = runner.invoke(app, ["due", "--now", "2036-01-01T00:00:00+00:00"]).stdout
    assert "privatecourse:c1" in out
    assert "committedcourse:c1" in out


def test_due_does_not_create_missing_committed_db(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest)])
    runner.invoke(app, ["due", "--now", "2036-01-01T00:00:00+00:00"])
    assert not (tmp_path / ".juku" / "committed.db").exists()


def test_due_explicit_missing_db_creates_nothing(tmp_path):
    missing = tmp_path / "nope.db"
    result = runner.invoke(
        app, ["due", "--db", str(missing), "--now", "2036-01-01T00:00:00+00:00"]
    )
    assert result.exit_code == 0
    assert not missing.exists()


def test_read_command_missing_db_creates_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["status", "whatever"])
    assert result.exit_code == 1
    assert not (tmp_path / ".juku" / "state.db").exists()


def test_grade_missing_db_creates_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["grade", "whatever", "c1", "--rating", "good"])
    assert result.exit_code == 1
    assert not (tmp_path / ".juku" / "state.db").exists()


def _snapshots(tmp_path):
    return set((tmp_path / ".juku" / "backups").glob("state.*.db"))


def test_write_command_creates_backup_snapshot(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest)])
    runner.invoke(app, ["grade", "pytorch", "tensors.creation", "--rating", "good"])
    assert _snapshots(tmp_path)


def test_read_command_creates_no_snapshot(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest)])
    before = _snapshots(tmp_path)
    runner.invoke(app, ["status", "pytorch"])
    runner.invoke(app, ["next", "pytorch"])
    runner.invoke(app, ["available", "pytorch"])
    assert _snapshots(tmp_path) == before


def test_verify_command_reports_ok(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest)])
    result = runner.invoke(app, ["verify"])
    assert result.exit_code == 0
    assert "ok" in result.stdout


def test_verify_missing_db_exits_1(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert runner.invoke(app, ["verify"]).exit_code == 1


def test_restore_recovers_corrupt_db(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest)])
    runner.invoke(
        app,
        [
            "grade",
            "pytorch",
            "tensors.creation",
            "--rating",
            "good",
            "--now",
            "2026-05-24T12:00:00+00:00",
        ],
    )
    (tmp_path / ".juku" / "state.db").write_bytes(b"corrupted" * 100)
    assert runner.invoke(app, ["verify"]).exit_code == 1

    restored = runner.invoke(app, ["restore", "--yes"])
    assert restored.exit_code == 0
    assert runner.invoke(app, ["verify"]).exit_code == 0
    status = runner.invoke(app, ["status", "pytorch"])
    assert "mastered" in status.stdout


def test_restore_aborts_without_yes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest)])
    result = runner.invoke(app, ["restore"], input="n\n")
    assert result.exit_code == 1


def test_restore_recovers_corrupt_symlinked_db(tmp_path, monkeypatch):
    # Mirror production: the engine repo's state.db is a symlink into a private repo.
    private = tmp_path / "private" / ".juku"
    private.mkdir(parents=True)
    engine = tmp_path / "engine"
    (engine / ".juku").mkdir(parents=True)
    (engine / ".juku" / "state.db").symlink_to(private / "state.db")
    monkeypatch.chdir(engine)

    manifest = _write_manifest(engine)
    assert runner.invoke(app, ["register", str(manifest)]).exit_code == 0
    runner.invoke(
        app,
        [
            "grade",
            "pytorch",
            "tensors.creation",
            "--rating",
            "good",
            "--now",
            "2026-05-24T12:00:00+00:00",
        ],
    )
    # Writes landed in the private target; snapshots live in the engine repo only.
    assert (private / "state.db").stat().st_size > 0
    assert list((engine / ".juku" / "backups").glob("state.*.db"))
    assert not (private / "backups").exists()

    (private / "state.db").write_bytes(b"corrupted" * 100)
    assert runner.invoke(app, ["verify"]).exit_code == 1
    assert runner.invoke(app, ["restore", "--yes"]).exit_code == 0
    assert (engine / ".juku" / "state.db").is_symlink()
    assert runner.invoke(app, ["verify"]).exit_code == 0
    assert "mastered" in runner.invoke(app, ["status", "pytorch"]).stdout
