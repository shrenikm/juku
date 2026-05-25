"""
Logging utilities for Juku.
"""

import logging


def get_logger(name: str) -> logging.Logger:
    """
    Return a configured logger that emits to stderr at INFO level.
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
