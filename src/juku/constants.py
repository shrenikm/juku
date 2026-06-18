"""
Project-wide constants for Juku.
"""

import datetime
from pathlib import Path

DEFAULT_DB_PATH = Path(".juku") / "state.db"
COMMITTED_DB_PATH = Path(".juku") / "committed.db"

# Engine-local, gitignored snapshots of the live state DB. They sit in a different
# failure domain than a symlinked (private-repo) live DB so a mishap in the backup
# target cannot take them down. Retention is generational: the newest few snapshots for
# intra-session step-back, plus one per day across roughly a week for daily recovery.
BACKUP_DIR_NAME = "backups"
BACKUP_RETENTION_COUNT = 5
BACKUP_DAILY_RETENTION_DAYS = 7

DESIRED_RETENTION = 0.9
ENABLE_FUZZING = False

# py-fsrs ships sub-day learning/relearning steps (1m, 10m) meant for same-session
# cramming. Juku reviews each concept at most once per session, so those steps trap a
# graded concept in the Learning state, due again within minutes, and the day-scale
# spaced-review schedule never starts. Empty steps make every graded review graduate
# straight to a stability-based, day-scale interval.
LEARNING_STEPS: tuple[datetime.timedelta, ...] = ()
RELEARNING_STEPS: tuple[datetime.timedelta, ...] = ()
