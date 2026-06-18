import datetime
import sqlite3

import pytest

from juku import backup
from juku.exceptions import IntegrityCheckFailed, SnapshotNotFoundError


def _make_db(path, value="a"):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS t (v TEXT)")
    conn.execute("INSERT INTO t (v) VALUES (?)", (value,))
    conn.commit()
    conn.close()


def _set_value(path, value):
    conn = sqlite3.connect(path)
    conn.execute("UPDATE t SET v = ?", (value,))
    conn.commit()
    conn.close()


def _read_value(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT v FROM t").fetchone()[0]
    finally:
        conn.close()


def _corrupt(path):
    path.write_bytes(b"this is definitely not a sqlite database" * 8)


def _now(day, hour=12):
    return datetime.datetime(2026, 6, day, hour, 0, 0, tzinfo=datetime.UTC)


def _live(tmp_path):
    path = tmp_path / ".juku" / "state.db"
    path.parent.mkdir(parents=True)
    return path


def test_snapshot_creates_verified_file(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    path = backup.snapshot(live, _now(1))
    assert path is not None
    assert path.exists()
    assert path.parent == tmp_path / ".juku" / "backups"
    assert "20260601T120000Z" in path.name
    assert _read_value(path) == "a"


def test_snapshot_skips_corrupt_live_and_preserves_existing(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    good = backup.snapshot(live, _now(1))
    assert good is not None
    _corrupt(live)
    assert backup.snapshot(live, _now(2)) is None
    assert good.exists()
    assert backup.list_snapshots(live)[0].integrity_ok


def test_snapshot_prune_keeps_one_per_day_across_a_week(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    for day in range(1, 11):
        assert backup.snapshot(live, _now(day)) is not None
    days = sorted(s.stamp.day for s in backup.list_snapshots(live))
    assert days == [4, 5, 6, 7, 8, 9, 10]


def test_snapshot_prune_keeps_recent_within_a_day(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    for day in (1, 2, 3):
        backup.snapshot(live, _now(day))
    for hour in range(1, 9):
        backup.snapshot(live, _now(4, hour=hour))
    snaps = backup.list_snapshots(live)
    day4_hours = sorted(s.stamp.hour for s in snaps if s.stamp.day == 4)
    other_days = sorted(s.stamp.day for s in snaps if s.stamp.day != 4)
    assert day4_hours == [4, 5, 6, 7, 8]
    assert other_days == [1, 2, 3]


def test_list_snapshots_newest_first(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    backup.snapshot(live, _now(1))
    backup.snapshot(live, _now(3))
    backup.snapshot(live, _now(2))
    snaps = backup.list_snapshots(live)
    assert [s.stamp.day for s in snaps] == [3, 2, 1]
    assert all(s.integrity_ok for s in snaps)


def test_restore_is_symlink_safe(tmp_path):
    external = tmp_path / "private" / ".juku"
    external.mkdir(parents=True)
    target = external / "state.db"
    _make_db(target, value="original")

    engine = tmp_path / "engine" / ".juku"
    engine.mkdir(parents=True)
    live = engine / "state.db"
    live.symlink_to(target)

    snap = backup.snapshot(live, _now(1))
    assert snap is not None
    assert snap.parent == engine / "backups"

    _corrupt(target)
    backup.restore(live, _now(2))

    assert live.is_symlink()
    assert _read_value(live) == "original"
    assert backup._integrity_ok(target)
    parked = list((engine / "backups").glob("state.pre-restore.*.db"))
    assert len(parked) == 1


def test_restore_skips_corrupt_snapshot_and_picks_latest_healthy(tmp_path):
    live = _live(tmp_path)
    _make_db(live, value="v1")
    backup.snapshot(live, _now(1))
    _set_value(live, "v2")
    newer = backup.snapshot(live, _now(2))
    _corrupt(newer)
    backup.restore(live, _now(3))
    assert _read_value(live) == "v1"


def test_restore_no_healthy_snapshot_raises(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    only = backup.snapshot(live, _now(1))
    _corrupt(only)
    with pytest.raises(SnapshotNotFoundError):
        backup.restore(live, _now(2))


def test_select_snapshot_explicit_corrupt_raises(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    only = backup.snapshot(live, _now(1))
    _corrupt(only)
    with pytest.raises(IntegrityCheckFailed):
        backup.select_snapshot(live, only)


def test_select_snapshot_missing_explicit_raises(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    with pytest.raises(SnapshotNotFoundError):
        backup.select_snapshot(live, tmp_path / "nope.db")


def test_verify_reports_live_and_snapshots(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    backup.snapshot(live, _now(1))
    report = backup.verify(live)
    assert report.live_ok
    assert len(report.snapshots) == 1
    assert report.snapshots[0].integrity_ok


def test_verify_flags_corrupt_live(tmp_path):
    live = _live(tmp_path)
    _make_db(live)
    _corrupt(live)
    report = backup.verify(live)
    assert not report.live_ok
