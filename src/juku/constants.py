"""
Project-wide constants for Juku.
"""

from pathlib import Path

DEFAULT_DB_PATH = Path(".juku") / "state.db"

INITIAL_EASE_FACTOR = 2.5
MIN_EASE_FACTOR = 1.3
FIRST_INTERVAL_DAYS = 1
SECOND_INTERVAL_DAYS = 6

PASS_QUALITY = 4
FAIL_QUALITY = 2
QUALITY_PASS_THRESHOLD = 3
