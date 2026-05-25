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
        f"Created: {today.isoformat()}\n"
        f"Freshness: {today.isoformat()}\n\n"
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
