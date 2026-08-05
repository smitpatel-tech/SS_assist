"""File handling: stability detection, sequential renaming, and moving.

Responsibilities
----------------
- Wait until Windows finishes writing a file before touching it.
- Compute the next sequential filename (``{prefix}{counter:03d}{ext}``).
- Atomically move the renamed file to the destination folder.
"""

import shutil
import time
from pathlib import Path

from core.logger import get_logger

logger = get_logger(__name__)

# File-types that the organizer accepts
SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg"})

# Stability-check tuning
_POLL_INTERVAL: float = 0.4      # seconds between size polls
_STABLE_HITS_REQUIRED: int = 3   # consecutive identical sizes needed
_MAX_WAIT_SECONDS: float = 30.0  # give up after this long


class FileNotReadyError(Exception):
    """Raised when a file does not stabilise within :data:`_MAX_WAIT_SECONDS`."""


class FileHandler:
    """Handles the full pipeline for a single screenshot file."""

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def wait_for_file_ready(self, path: Path) -> None:
        """Block the calling thread until *path* is fully written to disk.

        Uses a polling loop that considers the file "ready" once its size
        has been identical for :data:`_STABLE_HITS_REQUIRED` consecutive
        polls.  This handles Windows' multi-step write pattern for large
        PNG/JPEG files.

        Args:
            path: Path of the file to wait for.

        Raises:
            FileNotReadyError: If the file does not stabilise in time.
        """
        deadline = time.monotonic() + _MAX_WAIT_SECONDS
        stable_count = 0
        last_size = -1

        while time.monotonic() < deadline:
            try:
                current_size = path.stat().st_size
            except OSError:
                # File may still be appearing on the filesystem
                time.sleep(_POLL_INTERVAL)
                continue

            if current_size > 0 and current_size == last_size:
                stable_count += 1
                if stable_count >= _STABLE_HITS_REQUIRED:
                    logger.debug(
                        "File stable after %d polls: %s (%d bytes)",
                        stable_count, path.name, current_size,
                    )
                    return
            else:
                stable_count = 0

            last_size = current_size
            time.sleep(_POLL_INTERVAL)

        raise FileNotReadyError(
            f"File did not stabilise within {_MAX_WAIT_SECONDS}s: {path}"
        )

    def process_screenshot(
        self,
        src: Path,
        dest_folder: Path,
        prefix: str,
        counter: int,
    ) -> Path:
        """Wait for *src* to be ready, rename it sequentially, and move it.

        The destination filename follows the pattern::

            {prefix}{counter:03d}{original_extension}

        Example::

            Step_001.png

        If the computed destination already exists (e.g. a previous run
        left files behind), the counter is bumped automatically to avoid
        overwriting.

        Args:
            src: Absolute path of the incoming screenshot.
            dest_folder: Destination directory (created if absent).
            prefix: Filename prefix such as ``"Step_"``.
            counter: 1-based sequential index for this session.

        Returns:
            The :class:`~pathlib.Path` of the moved file.

        Raises:
            FileNotFoundError: If *src* no longer exists when processing starts.
            ValueError: If *src* has an unsupported extension.
            FileNotReadyError: If the file does not stabilise in time.
            PermissionError: If the source cannot be read or dest cannot
                             be written.
            OSError: For other I/O failures.
        """
        if not src.exists():
            raise FileNotFoundError(f"Source file vanished before processing: {src}")

        ext = src.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type '{ext}' — "
                f"expected one of {sorted(SUPPORTED_EXTENSIONS)}."
            )

        # Ensure the destination folder exists
        dest_folder.mkdir(parents=True, exist_ok=True)

        # Wait for Windows to finish writing
        self.wait_for_file_ready(src)

        # Build the exact destination name for this counter slot
        new_name = f"{prefix}{counter:03d}{ext}"
        dest = dest_folder / new_name

        # Strict collision guard — never silently bump the counter.
        # If this slot is already taken it means the session folder was
        # reused without clearing it first; raise so the caller can
        # surface a meaningful error to the user.
        if dest.exists():
            raise FileExistsError(
                f"Destination '{new_name}' already exists in '{dest_folder}'.\n"
                "Please clear the session folder or use a different session name."
            )

        shutil.move(str(src), str(dest))
        logger.info("Moved '%s'  ->  '%s'", src.name, dest)
        return dest

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
