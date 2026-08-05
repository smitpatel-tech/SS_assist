"""Watchdog-based folder monitor for detecting new screenshots.

Architecture
------------
:class:`ScreenshotEventHandler` is a Watchdog
:class:`~watchdog.events.FileSystemEventHandler` that filters ``on_created``
events to image files only and performs in-memory deduplication.

:class:`WatcherThread` wraps a Watchdog :class:`~watchdog.observers.Observer`
inside a daemon thread, providing a clean ``start`` / ``stop`` interface.
"""

from pathlib import Path
from typing import Callable, Optional, Set

from watchdog.events import FileCreatedEvent, FileSystemEventHandler
from watchdog.observers import Observer

from core.logger import get_logger

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg"})


# ---------------------------------------------------------------------------
# Event handler
# ---------------------------------------------------------------------------


class ScreenshotEventHandler(FileSystemEventHandler):
    """Watchdog event handler that reacts only to new image files.

    Args:
        on_new_file: Callback invoked with the :class:`~pathlib.Path` of
            each newly detected screenshot.
        ignore_folder: Optional absolute path of a folder whose contents
            must be ignored.  Used to prevent re-detecting files that
            were just moved into the session destination subfolder.
    """

    def __init__(
        self,
        on_new_file: Callable[[Path], None],
        ignore_folder: Optional[Path] = None,
    ) -> None:
        super().__init__()
        self._on_new_file = on_new_file
        self._ignore_folder: Optional[Path] = (
            ignore_folder.resolve() if ignore_folder else None
        )
        self._seen: Set[str] = set()  # deduplication cache

    def on_created(self, event: FileCreatedEvent) -> None:
        """Handle a ``FileCreatedEvent`` from Watchdog.

        Silently ignores:
        - Directory events.
        - Files with unsupported extensions.
        - Files created inside the ignore_folder (moved destination).
        - Duplicate events for the same path.
        """
        if event.is_directory:
            return

        path = Path(event.src_path)

        # Skip files that were created inside the session destination folder
        # (they are files we just moved there, not new screenshots)
        if self._ignore_folder is not None:
            try:
                path.resolve().relative_to(self._ignore_folder)
                logger.debug("Ignored event inside dest folder: %s", path.name)
                return
            except ValueError:
                pass  # path is NOT inside ignore_folder — process normally

        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            logger.debug("Ignored (unsupported type): %s", path.name)
            return

        key = str(path.resolve())
        if key in self._seen:
            logger.debug("Duplicate event ignored: %s", path.name)
            return

        self._seen.add(key)
        logger.debug("New screenshot detected: %s", path.name)
        self._on_new_file(path)


# ---------------------------------------------------------------------------
# Watcher thread wrapper
# ---------------------------------------------------------------------------


class WatcherThread:
    """Manages a Watchdog :class:`~watchdog.observers.Observer` as a daemon thread.

    Args:
        watch_folder: Directory to monitor for new screenshots.
        on_new_file: Callback invoked (from the watcher thread) for each
            new image file.
        ignore_folder: Optional subfolder whose events should be silently
            ignored (typically the session destination folder when it is
            inside the watch folder).
    """

    def __init__(
        self,
        watch_folder: Path,
        on_new_file: Callable[[Path], None],
        ignore_folder: Optional[Path] = None,
    ) -> None:
        self._watch_folder = watch_folder
        self._handler = ScreenshotEventHandler(on_new_file, ignore_folder=ignore_folder)
        self._observer: Optional[Observer] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the Watchdog observer.

        Raises:
            FileNotFoundError: If *watch_folder* does not exist.
            RuntimeError: If the observer is already running.
        """
        if self._observer and self._observer.is_alive():
            raise RuntimeError("WatcherThread is already running.")

        if not self._watch_folder.exists():
            raise FileNotFoundError(
                f"Watch folder does not exist: {self._watch_folder}\n"
                "Create the folder or update the path in Settings."
            )

        self._observer = Observer()
        self._observer.schedule(
            self._handler,
            str(self._watch_folder),
            recursive=False,
        )
        self._observer.daemon = True
        self._observer.start()
        logger.info("Watching for new screenshots in: %s", self._watch_folder)

    def stop(self) -> None:
        """Stop the observer and wait for its thread to finish (up to 5 s)."""
        if self._observer and self._observer.is_alive():
            self._observer.stop()
            self._observer.join(timeout=5)
            logger.info("Watcher stopped.")
        self._observer = None

    @property
    def is_running(self) -> bool:
        """``True`` when the observer thread is alive."""
        return self._observer is not None and self._observer.is_alive()
