"""
Command-line interface for Juku state bookkeeping.

This is internal plumbing invoked by the agent, not a user-facing surface.
"""

import datetime
import json
from pathlib import Path

import typer

from juku import backup
from juku.constants import COMMITTED_DB_PATH, DEFAULT_DB_PATH
from juku.enums import DomainType, Rating
from juku.exceptions import JukuError, ManifestError, StoreNotFoundError
from juku.models import Concept, ConceptState, CourseMeta
from juku.scaffold import scaffold_course
from juku.store import Store

app = typer.Typer(help="Juku learning-state bookkeeping.")


def _snapshot_after_write(db: Path) -> None:
    """
    Take a best-effort, integrity-gated backup snapshot after a successful write.

    Called only once the mutating command has succeeded and the store is closed. Backup
    is insurance, never the main event: snapshot swallows its own errors and returns
    None rather than failing the command.
    """
    backup.snapshot(db, datetime.datetime.now(datetime.UTC))


def _store(db: Path, *, create: bool = False) -> Store:
    """
    Open a store and ensure its schema exists.

    Read and update commands pass create=False: a missing DB raises instead of
    creating a stray, empty store from the wrong directory. Only registration
    legitimately brings a store into being.
    """
    if not create and not db.exists():
        raise StoreNotFoundError(db)
    store = Store(db)
    store.init_schema()
    return store


def _resolve_db(db: Path | None, committed: bool) -> Path:
    """
    Pick the state DB: an explicit --db wins, else the committed or private store.

    Private learning state lives in DEFAULT_DB_PATH (gitignored); courses the
    learner chose to version live in COMMITTED_DB_PATH (tracked).
    """
    if db is not None:
        return db
    return COMMITTED_DB_PATH if committed else DEFAULT_DB_PATH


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


def _validate_prerequisites(
    concepts: list[Concept], prerequisites: dict[str, list[str]]
) -> None:
    """
    Validate the prerequisite graph: known keys, no self-loops, acyclic.
    """
    keys = {c.key for c in concepts}
    for key, prereq_keys in prerequisites.items():
        if key not in keys:
            raise ManifestError(f"unknown prerequisite source key '{key}'")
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


def _load_manifest(
    path: Path,
) -> tuple[CourseMeta, list[Concept], dict[str, list[str]]]:
    """
    Read and validate a course manifest into a CourseMeta, concepts, and
    prerequisite adjacency dict.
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
        prerequisites = {
            item["key"]: list(item.get("prerequisites", []))
            for item in data["concepts"]
        }
    except (KeyError, ValueError, OSError) as exc:
        raise ManifestError(str(exc)) from exc
    _validate_concepts(concepts)
    _validate_prerequisites(concepts, prerequisites)
    return meta, concepts, prerequisites


@app.command()
def register(
    manifest: Path,
    db: Path | None = typer.Option(None),
    committed: bool = typer.Option(False, "--committed"),
) -> None:
    """
    Register a course and its concepts from a JSON manifest.
    """
    db_path = _resolve_db(db, committed)
    store = _store(db_path, create=True)
    try:
        meta, concepts, prerequisites = _load_manifest(manifest)
        store.register_course(meta, concepts, prerequisites)
        typer.echo(f"registered {meta.slug}: {len(concepts)} concepts")
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()
    _snapshot_after_write(db_path)


@app.command()
def status(
    course: str,
    db: Path | None = typer.Option(None),
    committed: bool = typer.Option(False, "--committed"),
) -> None:
    """
    Print the mastery status of every concept in a course.
    """
    store = _store(_resolve_db(db, committed))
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
    committed: bool = typer.Option(False, "--committed"),
) -> None:
    """
    Print the next unmastered concept for a course.
    """
    store = _store(_resolve_db(db, committed))
    try:
        concept = store.next_unmastered(course)
        typer.echo(concept.key if concept else "all concepts mastered")
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()


@app.command()
def available(
    course: str,
    db: Path | None = typer.Option(None),
    committed: bool = typer.Option(False, "--committed"),
) -> None:
    """
    Print the concepts whose prerequisites are all mastered.
    """
    store = _store(_resolve_db(db, committed))
    try:
        for concept in store.available_concepts(course):
            typer.echo(concept.key)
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
    committed: bool = typer.Option(False, "--committed"),
    now: str | None = typer.Option(None),
) -> None:
    """
    Record a review outcome for a concept.
    """
    db_path = _resolve_db(db, committed)
    store = _store(db_path)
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
    _snapshot_after_write(db_path)


@app.command()
def due(
    db: Path | None = typer.Option(None),
    now: str | None = typer.Option(None),
) -> None:
    """
    Print all concepts due for review on or before now.

    Reviews span both stores: with no --db, scan the private and committed DBs
    that exist on disk and merge by due time. An explicit --db queries only that
    DB. Never create a store file that does not already exist.
    """
    moment = _parse_now(now)
    if db is not None:
        db_paths = [db] if db.exists() else []
    else:
        db_paths = [p for p in (DEFAULT_DB_PATH, COMMITTED_DB_PATH) if p.exists()]
    states: list[ConceptState] = []
    try:
        for db_path in db_paths:
            store = _store(db_path)
            try:
                states.extend(store.due_concepts(moment))
            finally:
                store.close()
        for state in sorted(states, key=lambda s: s.schedule.due):
            typer.echo(f"{state.concept.course_slug}:{state.concept.key}")
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


@app.command()
def reset(
    course: str | None = typer.Option(None),
    from_concept: str | None = typer.Option(None),
    db: Path | None = typer.Option(None),
    committed: bool = typer.Option(False, "--committed"),
) -> None:
    """
    Reset learning state at system, course, or concept scope.
    """
    db_path = _resolve_db(db, committed)
    store = _store(db_path)
    try:
        store.reset(course_slug=course, from_concept_key=from_concept)
        typer.echo("reset complete")
    except (JukuError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        store.close()
    _snapshot_after_write(db_path)


@app.command()
def verify(
    db: Path | None = typer.Option(None),
    committed: bool = typer.Option(False, "--committed"),
) -> None:
    """
    Integrity-check the live state DB and all of its backup snapshots.
    """
    db_path = _resolve_db(db, committed)
    if not db_path.exists():
        typer.echo(f"error: {StoreNotFoundError(db_path)}", err=True)
        raise typer.Exit(code=1)
    report = backup.verify(db_path)
    typer.echo(f"live {db_path}: {'ok' if report.live_ok else 'FAILED'}")
    for info in report.snapshots:
        typer.echo(f"  {info.path.name}: {'ok' if info.integrity_ok else 'FAILED'}")
    if not report.live_ok:
        raise typer.Exit(code=1)


@app.command()
def restore(
    snapshot: Path | None = typer.Option(None, help="specific snapshot to restore"),
    db: Path | None = typer.Option(None),
    committed: bool = typer.Option(False, "--committed"),
    yes: bool = typer.Option(False, "--yes", help="skip the confirmation prompt"),
) -> None:
    """
    Restore the live state DB from a backup snapshot.

    With no --snapshot, the newest snapshot that passes its integrity check is used. The
    current DB is parked under the backups dir first, so the restore is reversible.
    """
    db_path = _resolve_db(db, committed)
    try:
        chosen = backup.select_snapshot(db_path, snapshot)
    except JukuError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    if not yes:
        typer.confirm(
            f"Restore {db_path} from {chosen.name}? "
            "The current DB is parked first, but its live state is overwritten.",
            abort=True,
        )
    try:
        backup.restore(
            db_path, datetime.datetime.now(datetime.UTC), snapshot_path=chosen
        )
        typer.echo(f"restored {db_path} from {chosen.name}")
    except JukuError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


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
