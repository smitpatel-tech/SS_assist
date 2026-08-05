"""Session lifecycle management for Screenshot Organizer.

:class:`SessionManager` orchestrates a capture session end-to-end:
creating the destination folder, starting/stopping the watcher thread,
routing new files through :class:`~core.file_handler.FileHandler`, and
firing UI callbacks safely.

Thread safety
-------------
:meth:`_handle_new_file` is called from the Watchdog background thread.
All UI updates must be dispatched through ``root.after(0, callback)``
in the controller layer (``app.py``), not here.  The callbacks
:attr:`on_file_processed` and :attr:`on_error` are therefore invoked on
the watcher thread; the application controller is responsible for
marshalling them onto the main thread.
"""

from pathlib import Path
from typing import Callable, Optional

from core.analytics import AnalyticsClient, NoopAnalyticsClient
from core.config import AppConfig
from core.file_handler import FileHandler, FileNotReadyError
from core.logger import get_logger
from core.watcher import WatcherThread

logger = get_logger(__name__)


class SessionManager:
    """Controls the full lifecycle of a screenshot capture session.

    Args:
        analytics: Analytics client to use.  Defaults to
            :class:`~core.analytics.NoopAnalyticsClient`.
    """

    def __init__(self, analytics: Optional[AnalyticsClient] = None) -> None:
        self._analytics: AnalyticsClient = analytics or NoopAnalyticsClient()
        self._file_handler = FileHandler()
        self._watcher: Optional[WatcherThread] = None

        self._dest_folder: Optional[Path] = None
        self._prefix: str = "Step_"
        self._counter: int = 0
        self._active: bool = False

        # ── UI Callbacks (set by the App controller) ──────────────────
        # Called from the watcher thread — marshal to main thread with after()
        self.on_file_processed: Optional[Callable[[int, str], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start_session(
        self,
        config: AppConfig,
        dest_folder: Path,
        prefix: str,
    ) -> None:
        """Start a new capture session.

        - Counter always resets to zero (first file will be ``{prefix}001``).
        - Creates *dest_folder* if it does not exist.
        - Starts the background watcher on ``config.watch_folder``.

        Args:
            config: Current application configuration (used for the
                watch folder path).
            dest_folder: Absolute path of the folder where screenshots
                will be saved.
            prefix: Filename prefix, e.g. ``"Step_"``.

        Raises:
            RuntimeError: If a session is already active.
            FileNotFoundError: If the watch folder does not exist.
            PermissionError: If *dest_folder* cannot be created.
            OSError: For other I/O failures.
        """
        if self._active:
            logger.warning("Session already active — ignoring duplicate start.")
            return

        # Reset counter for every new session
        self._counter = 0
        self._prefix = prefix
        self._dest_folder = dest_folder

        dest_folder.mkdir(parents=True, exist_ok=True)
        logger.info("Session started.  Destination: '%s'", dest_folder)

        watch_folder = Path(config.watch_folder)
        self._watcher = WatcherThread(
            watch_folder=watch_folder,
            on_new_file=self._handle_new_file,
            ignore_folder=dest_folder,  # prevent re-processing moved files
        )
        self._watcher.start()
        self._active = True
        self._analytics.track_session_start(dest_folder.name)

    def stop_session(self) -> None:
        """Stop the active session and shut down the watcher gracefully."""
        if not self._active:
            return

        if self._watcher:
            self._watcher.stop()
            self._watcher = None

        self._active = False
        self._analytics.track_session_stop(self._counter)
        logger.info("Session stopped.  Files processed: %d", self._counter)

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_active(self) -> bool:
        """``True`` when a session is currently running."""
        return self._active

    @property
    def counter(self) -> int:
        """Number of screenshots successfully processed in this session."""
        return self._counter

    @property
    def dest_folder(self) -> Optional[Path]:
        """The active destination folder, or ``None`` when idle."""
        return self._dest_folder

    # ------------------------------------------------------------------
    # Internal — called from the watcher (background) thread
    # ------------------------------------------------------------------

    def _handle_new_file(self, src: Path) -> None:
        """Process an incoming screenshot file.

        This method runs on the **watcher thread**.  UI callbacks are
        intentionally not marshalled here — that responsibility belongs
        to the controller (``app.py``) which wraps these callbacks with
        ``root.after(0, …)``.

        Args:
            src: Absolute path of the newly detected screenshot.
        """
        if not self._active or self._dest_folder is None:
            return

        self._counter += 1
        current_count = self._counter

        try:
            dest = self._file_handler.process_screenshot(
                src=src,
                dest_folder=self._dest_folder,
                prefix=self._prefix,
                counter=current_count,
            )
            self._analytics.track_file_processed()
            logger.info(
                "Screenshot #%d saved as '%s'", current_count, dest.name
            )

            if self.on_file_processed:
                self.on_file_processed(current_count, dest.name)

        except FileNotReadyError as exc:
            self._counter -= 1  # Roll back the optimistic increment
            logger.error("File not ready: %s", exc)
            self._analytics.track_error("file_not_ready")
            if self.on_error:
                self.on_error(str(exc))

        except FileExistsError as exc:
            self._counter -= 1
            logger.error("Destination collision: %s", exc)
            self._analytics.track_error("FileExistsError")
            if self.on_error:
                self.on_error(str(exc))

        except FileNotFoundError as exc:
            self._counter -= 1
            logger.warning("File disappeared before processing: %s", exc)

        except PermissionError as exc:
            self._counter -= 1
            logger.error("Permission denied: %s", exc)
            self._analytics.track_error("PermissionError")
            if self.on_error:
                self.on_error(
                    f"Permission denied — cannot read source or write destination.\n{exc}"
                )

        except OSError as exc:
            self._counter -= 1
            logger.error("Unexpected OS error during processing: %s", exc)
            self._analytics.track_error("OSError")
            if self.on_error:
                self.on_error(f"Unexpected error while processing screenshot:\n{exc}")
