"""Analytics interface for Screenshot Organizer.

The module is designed so the rest of the application only depends on
:class:`AnalyticsClient`.  Swapping in a real backend (GA4 Measurement
Protocol, Mixpanel, PostHog …) requires only replacing the concrete
class returned by :func:`build_analytics_client`.

Privacy guarantee
-----------------
No screenshot filenames, contents, or paths are ever sent.
Events carry only:
- An anonymous, randomly generated UUID (regenerated on every launch).
- Event name + minimal numeric metadata (e.g. ``files_processed``).
"""

import uuid
from abc import ABC, abstractmethod
from typing import Optional

import requests

from core.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Abstract interface
# ---------------------------------------------------------------------------


class AnalyticsClient(ABC):
    """Abstract base class for all analytics backends."""

    @abstractmethod
    def track_app_open(self) -> None:
        """Fire when the application window first appears."""
        ...

    @abstractmethod
    def track_session_start(self, session_name: str) -> None:
        """Fire when the user starts a capture session.

        Args:
            session_name: The session name (used only locally; NOT sent).
        """
        ...

    @abstractmethod
    def track_session_stop(self, files_processed: int) -> None:
        """Fire when the user stops a capture session.

        Args:
            files_processed: Number of screenshots moved in this session.
        """
        ...

    @abstractmethod
    def track_file_processed(self) -> None:
        """Fire each time a screenshot is successfully renamed and moved."""
        ...

    @abstractmethod
    def track_error(self, error_type: str) -> None:
        """Fire when a recoverable error is encountered.

        Args:
            error_type: Short class name or category of the error, e.g.
                ``"PermissionError"`` or ``"file_not_ready"``.
        """
        ...


# ---------------------------------------------------------------------------
# No-op implementation (default when analytics are disabled)
# ---------------------------------------------------------------------------


class NoopAnalyticsClient(AnalyticsClient):
    """Silent analytics client — all methods are no-ops."""

    def track_app_open(self) -> None:
        pass

    def track_session_start(self, session_name: str) -> None:
        pass

    def track_session_stop(self, files_processed: int) -> None:
        pass

    def track_file_processed(self) -> None:
        pass

    def track_error(self, error_type: str) -> None:
        pass


# ---------------------------------------------------------------------------
# Google Analytics 4 Measurement Protocol implementation (skeleton)
# ---------------------------------------------------------------------------


class GA4AnalyticsClient(AnalyticsClient):
    """GA4 Measurement Protocol analytics client.

    To activate real analytics:
    1. Create a GA4 property and a Data Stream (App type).
    2. Generate an API Secret under Admin → Data Streams → Measurement Protocol.
    3. Replace :attr:`GA4_MEASUREMENT_ID` and :attr:`GA4_API_SECRET` below.

    All requests are best-effort (fire-and-forget with a short timeout).
    Failures are logged at DEBUG level and never surfaced to the user.
    """

    # ── Replace these two values to enable real data collection ──────────
    GA4_MEASUREMENT_ID: str = "G-T47H5P1MNH"
    GA4_API_SECRET: str = "O7O116mNShu5m00RoVVNUA"
    # ─────────────────────────────────────────────────────────────────────

    GA4_ENDPOINT: str = "https://www.google-analytics.com/mp/collect"

    def __init__(self) -> None:
        # New UUID per app launch — never stored on disk, never sent as PII
        self._client_id: str = str(uuid.uuid4())

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _send(self, event_name: str, params: Optional[dict] = None) -> None:
        """Send a single event to the GA4 Measurement Protocol endpoint."""
        payload = {
            "client_id": self._client_id,
            "events": [{"name": event_name, "params": params or {}}],
        }
        try:
            resp = requests.post(
                self.GA4_ENDPOINT,
                params={
                    "measurement_id": self.GA4_MEASUREMENT_ID,
                    "api_secret": self.GA4_API_SECRET,
                },
                json=payload,
                timeout=5,
            )
            logger.debug(
                "Analytics event '%s' → HTTP %s", event_name, resp.status_code
            )
        except requests.RequestException as exc:
            # Analytics failures are non-critical — log and continue
            logger.debug("Analytics send failed (non-critical): %s", exc)

    # ------------------------------------------------------------------
    # AnalyticsClient implementation
    # ------------------------------------------------------------------

    def track_app_open(self) -> None:
        self._send("app_open")

    def track_session_start(self, session_name: str) -> None:
        # The session name is intentionally NOT sent to protect privacy
        self._send("session_start")

    def track_session_stop(self, files_processed: int) -> None:
        self._send("session_stop", {"files_processed": files_processed})

    def track_file_processed(self) -> None:
        self._send("file_processed")

    def track_error(self, error_type: str) -> None:
        self._send("app_error", {"error_type": error_type})


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def build_analytics_client(enabled: bool) -> AnalyticsClient:
    """Return the appropriate analytics client based on user preference.

    Args:
        enabled: ``True`` to use :class:`GA4AnalyticsClient`,
                 ``False`` to use the silent :class:`NoopAnalyticsClient`.

    Returns:
        An :class:`AnalyticsClient` instance.
    """
    if enabled:
        logger.info("Analytics enabled — using GA4 client.")
        return GA4AnalyticsClient()
    logger.info("Analytics disabled — using no-op client.")
    return NoopAnalyticsClient()
