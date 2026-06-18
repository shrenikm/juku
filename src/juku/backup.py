"""
Integrity-gated local snapshots of the Juku state DB, and restore from them.

Snapshots live in an engine-local, gitignored backups/ directory beside the live DB, so
they sit in a different failure domain than a symlinked (private-repo) live DB. Every
snapshot is verified with PRAGMA integrity_check before it is kept, and the live DB is
verified before a snapshot is taken, so a corrupt DB never overwrites good history.

Path discipline (the crux): a snapshot reads the live path directly (following the
symlink into the private repo) but is written beside the symlink's own parent (the
engine repo); a restore writes through live.resolve() (the concrete target) so the real
file is overwritten and the symlink is preserved.
"""

import datetime
import shutil
import sqlite3
from pathlib import Path

import attrs

from juku.constants import (
    BACKUP_DAILY_RETENTION_DAYS,
    BACKUP_DIR_NAME,
    BACKUP_RETENTION_COUNT,
)
from juku.exceptions import IntegrityCheckFailed, SnapshotNotFoundError
from juku.logging_utils import get_logger

_LOGGER = get_logger("Backup")

_STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
_PRE_RESTORE_INFIX = "pre-restore"
_OK = "ok"


@attrs.frozen
class SnapshotInfo:
    """
    A single backup file on disk, with its parsed timestamp and integrity status.
    """

    path: Path
    stamp: datetime.datetime
    source_stem: str
    integrity_ok: bool


@attrs.frozen
class VerifyReport:
    """
    Health of the live DB together with all of its snapshots.
    """

    live_path: Path
    live_ok: bool
    snapshots: list[SnapshotInfo]


def _integrity_ok(db_path: Path) -> bool:
    """
    Return whether a SQLite DB passes PRAGMA integrity_check.

    A missing or non-database file is not ok. Uses a short-lived connection so it never
    disturbs any caller's connection.
    """
    if not db_path.exists():
        return False
    try:
        conn = sqlite3.connect(db_path)
        try:
            row = conn.execute("PRAGMA integrity_check").fetchone()
        finally:
            conn.close()
    except sqlite3.DatabaseError:
        return False
    return bool(row) and row[0] == _OK


def backups_dir(live_db_path: Path) -> Path:
    """
    Return the engine-local backups directory beside the live DB path.

    Uses the live path's own parent (not its symlink target), so snapshots land in the
    engine repo, a different failure domain than a symlinked private-repo live DB.
    """
    return live_db_path.parent / BACKUP_DIR_NAME


def _format_stamp(now: datetime.datetime) -> str:
    """
    Render a UTC timestamp into a lexicographically sortable filename stamp.
    """
    return now.astimezone(datetime.UTC).strftime(_STAMP_FORMAT)


def _snapshot_name(source_stem: str, now: datetime.datetime) -> str:
    """
    Build a snapshot filename namespaced by the live DB's stem and stamped in UTC.
    """
    return f"{source_stem}.{_format_stamp(now)}.db"


def _online_backup(source_path: Path, dest_path: Path) -> None:
    """
    Copy a SQLite DB consistently via the online-backup API (safe even mid-write).
    """
    source = sqlite3.connect(source_path)
    dest = sqlite3.connect(dest_path)
    try:
        source.backup(dest)
    finally:
        dest.close()
        source.close()


def _snapshot_entries(live_db_path: Path) -> list[tuple[Path, datetime.datetime]]:
    """
    Return (path, stamp) for every snapshot of this DB, newest first.

    Pre-restore safety copies and any non-matching files are ignored. No integrity check
    is run here, so this stays cheap on the hot path (called after every write).
    """
    source_stem = live_db_path.stem
    directory = backups_dir(live_db_path)
    if not directory.exists():
        return []
    prefix = f"{source_stem}."
    entries: list[tuple[Path, datetime.datetime]] = []
    for path in directory.iterdir():
        name = path.name
        if not name.startswith(prefix) or not name.endswith(".db"):
            continue
        middle = name[len(prefix) : -len(".db")]
        if _PRE_RESTORE_INFIX in middle:
            continue
        try:
            stamp = datetime.datetime.strptime(middle, _STAMP_FORMAT).replace(
                tzinfo=datetime.UTC
            )
        except ValueError:
            continue
        entries.append((path, stamp))
    entries.sort(key=lambda item: item[1], reverse=True)
    return entries


def list_snapshots(live_db_path: Path) -> list[SnapshotInfo]:
    """
    Return all snapshots of the live DB, newest first, each with its integrity status.
    """
    source_stem = live_db_path.stem
    return [
        SnapshotInfo(
            path=path,
            stamp=stamp,
            source_stem=source_stem,
            integrity_ok=_integrity_ok(path),
        )
        for path, stamp in _snapshot_entries(live_db_path)
    ]


def _prune(live_db_path: Path) -> None:
    """
    Delete snapshots not protected by the generational retention policy.

    A snapshot survives if it is among the newest BACKUP_RETENTION_COUNT, or it is the
    newest snapshot of its calendar day and that day is within the most recent
    BACKUP_DAILY_RETENTION_DAYS distinct days that have snapshots.
    """
    entries = _snapshot_entries(live_db_path)
    keep: set[Path] = {path for path, _ in entries[:BACKUP_RETENTION_COUNT]}

    # entries are newest-first, so the first path seen for a day is that day's newest.
    newest_per_day: dict[datetime.date, Path] = {}
    for path, stamp in entries:
        newest_per_day.setdefault(stamp.date(), path)
    for day in sorted(newest_per_day, reverse=True)[:BACKUP_DAILY_RETENTION_DAYS]:
        keep.add(newest_per_day[day])

    for path, _ in entries:
        if path not in keep:
            path.unlink()
            _LOGGER.debug("pruned snapshot %s", path.name)


def snapshot(live_db_path: Path, now: datetime.datetime) -> Path | None:
    """
    Take an integrity-verified snapshot of the live DB, prune old ones, return its path.

    Returns None without writing anything if the live DB is missing or fails its
    integrity check, so a corrupt DB never overwrites good history. Filesystem or
    SQLite errors while writing are logged and swallowed (best-effort insurance) and
    yield None.
    """
    if not _integrity_ok(live_db_path):
        _LOGGER.warning(
            "live DB at %s failed integrity_check; skipping snapshot. "
            "Run 'juku verify' / 'juku restore'.",
            live_db_path,
        )
        return None

    directory = backups_dir(live_db_path)
    directory.mkdir(parents=True, exist_ok=True)
    final_path = directory / _snapshot_name(live_db_path.stem, now)
    tmp_path = final_path.with_name(final_path.name + ".tmp")
    try:
        _online_backup(live_db_path, tmp_path)
        if not _integrity_ok(tmp_path):
            tmp_path.unlink(missing_ok=True)
            _LOGGER.error("snapshot of %s failed verification; discarded", live_db_path)
            return None
        tmp_path.replace(final_path)
    except (sqlite3.DatabaseError, OSError) as exc:
        tmp_path.unlink(missing_ok=True)
        _LOGGER.error("failed to snapshot %s: %s", live_db_path, exc)
        return None
    _prune(live_db_path)
    _LOGGER.debug("snapshot written to %s", final_path)
    return final_path


def select_snapshot(live_db_path: Path, snapshot_path: Path | None) -> Path:
    """
    Choose the snapshot to restore from: an explicit one, else the newest healthy one.

    An explicit snapshot must exist and pass its integrity check. Otherwise corrupt
    snapshots are skipped and the newest passing one wins; raise if none qualify.
    """
    if snapshot_path is not None:
        if not snapshot_path.exists():
            raise SnapshotNotFoundError(str(snapshot_path))
        if not _integrity_ok(snapshot_path):
            raise IntegrityCheckFailed(
                f"snapshot {snapshot_path} failed integrity_check"
            )
        return snapshot_path
    for info in list_snapshots(live_db_path):
        if info.integrity_ok:
            return info.path
    raise SnapshotNotFoundError(
        f"no healthy snapshot found in {backups_dir(live_db_path)}"
    )


def verify(live_db_path: Path) -> VerifyReport:
    """
    Integrity-check the live DB and every snapshot and return a report.
    """
    return VerifyReport(
        live_path=live_db_path,
        live_ok=_integrity_ok(live_db_path),
        snapshots=list_snapshots(live_db_path),
    )


def restore(
    live_db_path: Path,
    now: datetime.datetime,
    snapshot_path: Path | None = None,
) -> Path:
    """
    Restore the live DB from a snapshot, parking the current live DB first.

    The current live DB is copied to a pre-restore safety file (raw copy, since a
    corrupt DB cannot be online-backed-up) so the restore is reversible and the evidence
    is kept. The chosen snapshot is written through live.resolve() (the concrete target)
    so a symlinked live path keeps pointing at a freshly-written real file. Returns the
    snapshot used.
    """
    chosen = select_snapshot(live_db_path, snapshot_path)
    directory = backups_dir(live_db_path)
    directory.mkdir(parents=True, exist_ok=True)

    if live_db_path.exists():
        parked = directory / (
            f"{live_db_path.stem}.{_PRE_RESTORE_INFIX}.{_format_stamp(now)}.db"
        )
        shutil.copy2(live_db_path, parked)
        _LOGGER.info("parked current DB at %s before restore", parked.name)

    target = live_db_path.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    restored_tmp = target.with_name(f".{target.name}.restore-tmp")
    try:
        _online_backup(chosen, restored_tmp)
        if not _integrity_ok(restored_tmp):
            restored_tmp.unlink(missing_ok=True)
            raise IntegrityCheckFailed(
                f"restored DB from {chosen.name} failed integrity_check"
            )
        restored_tmp.replace(target)
    except (sqlite3.DatabaseError, OSError) as exc:
        restored_tmp.unlink(missing_ok=True)
        raise IntegrityCheckFailed(f"restore from {chosen.name} failed: {exc}") from exc
    _LOGGER.info("restored %s from %s", target, chosen.name)
    return chosen
