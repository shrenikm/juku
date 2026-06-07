"""
Project-wide constants for Juku.
"""

from pathlib import Path

DEFAULT_DB_PATH = Path(".juku") / "state.db"
COMMITTED_DB_PATH = Path(".juku") / "committed.db"

DESIRED_RETENTION = 0.9
ENABLE_FUZZING = False
