"""
Project-wide constants for Juku.
"""

from pathlib import Path

DEFAULT_DB_PATH = Path(".juku") / "state.db"

DESIRED_RETENTION = 0.9
ENABLE_FUZZING = False
