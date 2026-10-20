"""Configuration management for Screenshot Organizer.

Defines the :class:`AppConfig` dataclass and :class:`ConfigManager`,
which loads and saves ``settings.json`` in the project root directory.
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from core.logger import get_logger

logger = get_logger(__name__)

import os
import sys

# Determine the project root or the executable directory
if getattr(sys, 'frozen', False):
    # Running as a PyInstaller bundle (.exe)
    APP_ROOT = Path(sys.executable).parent
else:
    # Running as a standard Python script
    APP_ROOT = Path(__file__).resolve().parent.parent

# Use standard Windows AppData folder to prevent cluttering the .exe location
_appdata = os.environ.get('APPDATA')
if _appdata:
    CONFIG_DIR = Path(_appdata) / "ScreenshotOrganizer"
else:
    CONFIG_DIR = Path.home() / ".screenshot_organizer"

CONFIG_DIR.mkdir(parents=True, exist_ok=True)
SETTINGS_FILE: Path = CONFIG_DIR / "settings.json"

# Default Windows Screenshots path — used if the config has no watch_folder set
DEFAULT_WATCH_FOLDER: str = str(Path.home() / "Pictures" / "Screenshots")


@dataclass
class AppConfig:
    """All user-configurable application settings."""

    watch_folder: str = DEFAULT_WATCH_FOLDER
    last_dest_folder: str = ""
    default_prefix: str = "Step_"
    theme: str = "dark"
    last_session_name: str = ""
    analytics_enabled: bool = True
    last_docx_path: str = ""


class ConfigManager:
    """Loads and persists :class:`AppConfig` to ``settings.json``."""

    def __init__(self) -> None:
        self._config: AppConfig = AppConfig()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def config(self) -> AppConfig:
        """Return the currently loaded configuration."""
        return self._config

    def load(self) -> AppConfig:
        """Load settings from ``settings.json``.

        Returns defaults when the file is absent or contains invalid JSON.
        New keys added in later versions are filled with their defaults
        (forward-compatible loading).

        Returns:
            The loaded :class:`AppConfig`.
        """
        if not SETTINGS_FILE.exists():
            logger.info("No settings.json found — using defaults.")
            self._config = AppConfig()
            return self._config

        try:
            with SETTINGS_FILE.open("r", encoding="utf-8") as fh:
                data: dict[str, Any] = json.load(fh)

            # Merge with defaults so any missing keys fall back gracefully
            defaults = asdict(AppConfig())
            defaults.update({k: v for k, v in data.items() if k in defaults})

            # Ensure watch_folder is never empty after load
            if not defaults.get("watch_folder"):
                defaults["watch_folder"] = DEFAULT_WATCH_FOLDER

            self._config = AppConfig(**defaults)
            logger.info("Settings loaded from %s", SETTINGS_FILE)

        except (json.JSONDecodeError, TypeError, KeyError) as exc:
            logger.warning("Could not parse settings (%s) — using defaults.", exc)
            self._config = AppConfig()

        return self._config

    def save(self) -> None:
        """Persist the current :class:`AppConfig` to ``settings.json``."""
        try:
            with SETTINGS_FILE.open("w", encoding="utf-8") as fh:
                json.dump(asdict(self._config), fh, indent=2)
            logger.info("Settings saved to %s", SETTINGS_FILE)
        except OSError as exc:
            logger.error("Failed to save settings: %s", exc)

    def update(self, new_config: AppConfig) -> None:
        """Replace the in-memory config and immediately save it.

        Args:
            new_config: The replacement :class:`AppConfig`.
        """
        self._config = new_config
        self.save()
