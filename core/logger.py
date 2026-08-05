"""Logging configuration for Screenshot Organizer.

Provides a factory function that returns named loggers backed by a
rotating file handler (logs/app.log) and an optional console handler.
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Application root is two levels up from this file: core/ → root
APP_ROOT: Path = Path(__file__).resolve().parent.parent
LOGS_DIR: Path = APP_ROOT / "logs"
LOG_FILE: Path = LOGS_DIR / "app.log"

_INITIALIZED: set[str] = set()


def get_logger(name: str) -> logging.Logger:
    """Return a named logger.  Configures handlers on first call only.

    Args:
        name: Logger name, typically ``__name__``.

    Returns:
        A :class:`logging.Logger` with a rotating file handler and a
        console handler attached.
    """
    logger = logging.getLogger(name)

    if name in _INITIALIZED:
        return logger

    _INITIALIZED.add(name)
    logger.setLevel(logging.DEBUG)

    # Ensure logs/ directory exists before attaching the file handler
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    # --- Rotating file handler (5 MB × 3 backups) ---
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )

    # --- Console handler (INFO and above) ---
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        logging.Formatter("[%(levelname)s] %(name)s: %(message)s")
    )

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger
