"""
Command-line interface for Juku state bookkeeping.

This is internal plumbing invoked by Claude, not a user-facing surface.
"""

import datetime
import json
from pathlib import Path

import typer

from juku.constants import DEFAULT_DB_PATH, LOCAL_DB_PATH
from juku.enums import DomainType, Rating
from juku.exceptions import JukuError, ManifestError
from juku.models import Concept, ConceptState, CourseMeta
from juku.scaffold import scaffold_course
from juku.store import Store

app = typer.Typer(help="Juku learning-state bookkeeping.")


def _store(db: Path) -> Store:
    """
    Open a store and ensure its schema exists.
    """
    store = Store(db)
    store.init_schema()
    return store


def _resolve_db(db: Path | None, local: bool) -> Path:
    """
    Pick the state DB: an explicit --db wins, else the local or committed store.
    """
    if db is not None:
        return db
    return LOCAL_DB_PATH if local else DEFAULT_DB_PATH


def _parse_now(value: str | None) -> datetime.datetime:
    """
    Return the provided ISO-8601 datetime normalized to UTC, or the current
    UTC time.
    """
    if value is None:
        return datetime.datetime.now(datetime.UTC)
    parsed = datetime.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=datetime.UTC)
    return parsed.astimezone(datetime.UTC)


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


def _load_manifest(path: Path) -> tuple[CourseMeta, list[Concept]]:
    """
    Read and validate a course manifest into a CourseMeta and concepts.
    """
    try:
        data = json.loads(path.read_text())
        slug = data["slug"]
        meta = CourseMeta(
            slug=slug,
            title=data["title"],
            domain=DomainType(data["domain"]),
            created_at=datetime.date.today(),
            freshness_date=datetime.date.fromisoformat(data["freshness_date"]),
        )
        concepts = [
            Concept(
                course_slug=slug,
                key=item["key"],
                title=item["title"],
                order_index=item["order_index"],
            )
            for item in data["concepts"]
        ]
    except (KeyError, ValueError, OSError) as exc:
        raise ManifestError(str(exc)) from exc
    _validate_concepts(concepts)
    return meta, concepts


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
    try:
        meta, concepts = _load_manifest(manifest)
        store.register_course(meta, concepts)
        typer.echo(f"registered {meta.slug}: {len(concepts)} concepts")
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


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
    try:
        for state in store.concept_states(course):
            due_str = state.schedule.due.isoformat() if state.schedule.due else "-"
            typer.echo(
                f"{state.concept.order_index:>3} {state.concept.key:<30} "
                f"{state.status.value:<12} due={due_str}"
            )
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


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
    try:
        concept = store.next_unmastered(course)
        typer.echo(concept.key if concept else "all concepts mastered")
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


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
    try:
        state = store.grade(
            course, concept, Rating.from_result(rating), _parse_now(now)
        )
        typer.echo(f"{concept}: {state.status.value}")
    except (JukuError, ValueError, KeyError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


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
    try:
        store.reset(course_slug=course, from_concept_key=from_concept)
        typer.echo("reset complete")
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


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


if __name__ == "__main__":
    app()
