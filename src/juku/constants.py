"""
Project-wide constants for Juku.
"""

from pathlib import Path

DEFAULT_DB_PATH = Path(".juku") / "state.db"
LOCAL_DB_PATH = Path(".juku") / "local.db"

DESIRED_RETENTION = 0.9
ENABLE_FUZZING = False
