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
    assert "a" in out and "b" not in out.split()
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
