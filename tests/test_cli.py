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


def test_next_and_grade_and_due(tmp_path):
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
            "--result",
            "pass",
            "--db",
            str(db),
            "--today",
            "2026-05-24",
        ],
    )
    assert graded.exit_code == 0
    assert "mastered" in graded.stdout

    due = runner.invoke(app, ["due", "--db", str(db), "--today", "2026-05-25"])
    assert "tensors.creation" in due.stdout


def test_reset_course(tmp_path):
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    runner.invoke(
        app,
        ["grade", "pytorch", "tensors.creation", "--result", "pass", "--db", str(db)],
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


def test_register_malformed_manifest_exits_1(tmp_path):
    db = tmp_path / "state.db"
    bad = tmp_path / "bad.json"
    bad.write_text('{"title": "No slug here"}')
    result = runner.invoke(app, ["register", str(bad), "--db", str(db)])
    assert result.exit_code == 1


def test_status_unknown_course_exits_1(tmp_path):
    db = tmp_path / "state.db"
    result = runner.invoke(app, ["status", "nope", "--db", str(db)])
    assert result.exit_code == 1


def test_reset_from_concept_without_course_exits_1(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    result = runner.invoke(
        app, ["reset", "--from-concept", "tensors.creation", "--db", str(db)]
    )
    assert result.exit_code == 1


def test_grade_invalid_result_exits_1(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    manifest = _write_manifest(tmp_path)
    runner.invoke(app, ["register", str(manifest), "--db", str(db)])
    result = runner.invoke(
        app,
        ["grade", "pytorch", "tensors.creation", "--result", "bogus", "--db", str(db)],
    )
    assert result.exit_code == 1
