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
    assert "Freshness:" in text


def test_scaffold_refuses_existing_course(tmp_path):
    scaffold_course(tmp_path, "dup", "Dup", DomainType.THEORY, TODAY)
    with pytest.raises(FileExistsError):
        scaffold_course(tmp_path, "dup", "Dup", DomainType.THEORY, TODAY)
