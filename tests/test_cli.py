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
        [
            "grade",
            "committedcourse",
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
            "localcourse",
            "c1",
            "--rating",
            "good",
            "--local",
            "--now",
            "2026-05-24T12:00:00+00:00",
        ],
    )
    out = runner.invoke(app, ["due", "--now", "2036-01-01T00:00:00+00:00"]).stdout
    assert "committedcourse:c1" in out
    assert "localcourse:c1" in out


def test_due_does_not_create_missing_local_db(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest)])
    runner.invoke(app, ["due", "--now", "2036-01-01T00:00:00+00:00"])
    assert not (tmp_path / ".juku" / "local.db").exists()
