"""Screenshot Organizer — Application entry point and main controller.

This module owns:
- The root :class:`ctk.CTk` window.
- Wiring between the UI (:class:`~gui.home.HomeFrame`) and the core
  modules (:class:`~core.session_manager.SessionManager`,
  :class:`~core.config.ConfigManager`, analytics).
- Thread-safe dispatch of background-thread events back to the main
  Tkinter event loop via ``root.after(0, callback)``.

Run with::

    python app.py
"""

import os
import sys
import tkinter.messagebox as messagebox
from pathlib import Path
from typing import Optional

import customtkinter as ctk
from PIL import Image

from core.analytics import build_analytics_client
from core.config import AppConfig, ConfigManager
from core.logger import get_logger
from core.session_manager import SessionManager
from gui.about import AboutDialog
from gui.home import HomeFrame
from gui.settings import SettingsDialog
from gui.word_replacer import WordReplacerDialog

logger = get_logger(__name__)

APP_NAME = "Screenshot Organizer"
APP_VERSION = "1.0.0"

# Path to the bundled or development-time assets directory
_ASSETS_DIR = Path(__file__).resolve().parent / "assets"


# ---------------------------------------------------------------------------
# Main application class
# ---------------------------------------------------------------------------


class ScreenshotOrganizerApp(ctk.CTk):
    """Root window and primary MVC controller for Screenshot Organizer.

    Responsibilities:
    - Apply theme and window geometry.
    - Bootstrap core modules.
    - Handle all action events from :class:`~gui.home.HomeFrame`.
    - Marshal background-thread callbacks onto the Tkinter main thread.
    """

    def __init__(self) -> None:
        # ── Configuration ────────────────────────────────────────────
        self.config_manager = ConfigManager()
        self.config: AppConfig = self.config_manager.load()

        # Apply theme *before* super().__init__() so the window opens correctly
        ctk.set_appearance_mode(self.config.theme)
        ctk.set_default_color_theme("blue")

        super().__init__()

        # ── Window setup ─────────────────────────────────────────────
        self.title(APP_NAME)
        self.geometry("680x700")
        self.minsize(600, 600)
        self.resizable(True, True)
        self._set_window_icon()

        # ── Core modules ─────────────────────────────────────────────
        self.analytics = build_analytics_client(self.config.analytics_enabled)
        self.session_manager = SessionManager(analytics=self.analytics)

        # Thread-safe UI callbacks: watcher thread → main thread via after()
        self.session_manager.on_file_processed = self._on_file_processed_cb
        self.session_manager.on_error = self._on_error_cb

        # Active Word Replacer dialog reference (non-modal desktop window)
        self._word_replacer_dialog: Optional[WordReplacerDialog] = None

        # ── Home frame ───────────────────────────────────────────────
        self.home = HomeFrame(self, app=self)
        self.home.pack(fill="both", expand=True)

        # ── Window close protocol ─────────────────────────────────────
        self.protocol("WM_DELETE_WINDOW", self.exit_action)

        logger.info("Application started — %s v%s", APP_NAME, APP_VERSION)
        self.analytics.track_app_open()

    # ------------------------------------------------------------------
    # Window icon
    # ------------------------------------------------------------------

    def _set_window_icon(self) -> None:
        """Attempt to set the window icon from assets/logo.ico or logo.png."""
        ico_path = _ASSETS_DIR / "logo.ico"
        png_path = _ASSETS_DIR / "logo.png"

        try:
            if ico_path.exists():
                self.iconbitmap(str(ico_path))
            elif png_path.exists():
                img = Image.open(png_path).resize((64, 64), Image.LANCZOS)
                import tkinter as tk
                from PIL import ImageTk
                self._icon_photo = ImageTk.PhotoImage(img)
                self.iconphoto(True, self._icon_photo)
        except Exception as exc:
            logger.debug("Could not set window icon: %s", exc)

    # ------------------------------------------------------------------
    # Action handlers — wired to HomeFrame buttons
    # ------------------------------------------------------------------

    def start_session_action(self) -> None:
        """Validate inputs and launch a new capture session."""
        session_name = self.home.get_session_name()
        dest_str = self.home.get_dest_folder()
        prefix = self.home.get_prefix()
        watch_str = self.config.watch_folder

        # ── Validation ───────────────────────────────────────────────
        if not session_name:
            messagebox.showwarning(
                "Missing Session Name",
                "Please enter a session name before starting.",
                parent=self,
            )
            return

        if not dest_str or not watch_str:
            messagebox.showwarning(
                "Missing Paths",
                "Please ensure both Watch and Destination folders are set.",
                parent=self,
            )
            return

        # ── Guard: Prevent destination inside the watch folder ─────────
        dest_path = Path(dest_str).resolve() / session_name
        watch_path = Path(watch_str).resolve()
        if watch_path in dest_path.parents or watch_path == dest_path:
            messagebox.showwarning(
                "Wrong Destination Folder",
                "Your destination folder is inside the Screenshots folder —\n"
                "that\'s the same folder the app is watching for new screenshots.\n\n"
                "This causes a conflict: the app would try to move files into\n"
                "a folder it is also watching, which can create an infinite loop.\n\n"
                "What to do:\n"
                f"  1. Click \'Browse\' next to Destination\n"
                f"  2. Navigate to Documents (or Desktop)\n"
                f"  3. Create a NEW folder there (e.g. \'Practicals\')\n"
                f"  4. Select that folder and click OK\n\n"
                f"Example valid path:\n"
                f"  Documents\\Practicals  (then session name becomes a subfolder)",
                parent=self,
            )
            return

        # ── Handle existing session content ───────────────────────────
        if dest_path.exists():
            files = list(dest_path.iterdir())
            if files:
                result = messagebox.askyesnocancel(
                    "Folder Exists",
                    f"'{dest_path.name}' already contains {len(files)} file(s).\n\n"
                    "Click 'Yes' to clear the folder and start fresh (001),\n"
                    "or 'No' to append to the existing counter.",
                    parent=self,
                )
                if result is None:  # Cancel
                    return
                elif result is True:  # Yes: Clear
                    for f in files:
                        try:
                            f.unlink()
                        except OSError as e:
                            logger.error("Failed to clear file %s: %s", f, e)

        # ── Persist last-used values ──────────────────────────────────
        self.config.last_dest_folder = dest_str
        self.config.last_session_name = session_name
        self.config.default_prefix = prefix
        self.config_manager.save()

        # ── Start session ─────────────────────────────────────────────
        try:
            self.session_manager.start_session(
                config=self.config,
                dest_folder=dest_path,
                prefix=prefix,
            )
        except FileNotFoundError as exc:
            messagebox.showerror(
                "Watch Folder Not Found",
                f"{exc}\n\nPlease update the watch folder path in Settings.",
                parent=self,
            )
            return
        except PermissionError as exc:
            messagebox.showerror(
                "Permission Denied",
                f"Cannot create the session folder:\n{exc}",
                parent=self,
            )
            return
        except OSError as exc:
            messagebox.showerror(
                "Error Starting Session",
                f"An unexpected error occurred:\n{exc}",
                parent=self,
            )
            return

        self.home.set_session_active(True)
        self.home.reset_counter()
        self.home.set_status_bar(
            f"Session '{session_name}'  ->  {dest_path}"
        )
        logger.info("Session '%s' started.  Destination: %s", session_name, dest_path)

    def stop_session_action(self) -> None:
        """Stop the active capture session."""
        self.session_manager.stop_session()
        self.home.set_session_active(False)
        count = self.session_manager.counter
        self.home.set_status_bar(
            f"Session stopped  •  {count} screenshot{'s' if count != 1 else ''} captured."
        )

    def open_folder_action(self) -> None:
        """Open the session destination folder in Windows Explorer."""
        dest_str = self.home.get_dest_folder()
        session_name = self.home.get_session_name()

        folder: Optional[Path] = None

        # Prefer the specific session sub-folder
        if dest_str and session_name:
            candidate = Path(dest_str) / session_name
            if candidate.exists():
                folder = candidate

        # Fall back to the base destination folder
        if folder is None and dest_str:
            candidate = Path(dest_str)
            if candidate.exists():
                folder = candidate

        if folder is None:
            messagebox.showinfo(
                "Folder Not Found",
                "No session folder exists yet.  Start a session first.",
                parent=self,
            )
            return

        try:
            os.startfile(str(folder))
        except OSError as exc:
            messagebox.showerror(
                "Cannot Open Folder",
                f"Could not open folder in Explorer:\n{exc}",
                parent=self,
            )

    def open_word_replacer_action(self) -> None:
        """Open the Word Document Image Replacer window."""
        # If an instance is already open, bring it to the front and un-minimize if needed
        if self._word_replacer_dialog is not None:
            try:
                if self._word_replacer_dialog.winfo_exists():
                    if self._word_replacer_dialog.state() == "iconic":
                        self._word_replacer_dialog.deiconify()
                    self._word_replacer_dialog.lift()
                    self._word_replacer_dialog.focus_force()
                    return
            except Exception:
                self._word_replacer_dialog = None

        def _on_docx_used(docx_path: str) -> None:
            self.config.last_docx_path = docx_path
            self.config_manager.save()

        def _on_dialog_close() -> None:
            self._word_replacer_dialog = None

        # Do not remember or pre-populate the pictures folder path
        self._word_replacer_dialog = WordReplacerDialog(
            parent=self,
            initial_folder=None,
            initial_docx=self.config.last_docx_path or None,
            on_docx_used=_on_docx_used,
            on_close=_on_dialog_close,
        )

    def open_settings_action(self) -> None:
        """Open the Settings dialog."""
        dialog = SettingsDialog(
            parent=self,
            config=self.config,
            on_save=self._on_settings_saved,
        )
        dialog.grab_set()
        self.wait_window(dialog)

    def open_about_action(self) -> None:
        """Open the About dialog."""
        dialog = AboutDialog(parent=self, version=APP_VERSION)
        dialog.grab_set()
        self.wait_window(dialog)

    def exit_action(self) -> None:
        """Gracefully shut down — stop any active session and save config."""
        if self.session_manager.is_active:
            answer = messagebox.askyesno(
                "Session Still Running",
                "A capture session is active.  Stop it and exit?",
                parent=self,
            )
            if not answer:
                return
            self.session_manager.stop_session()

        if self._word_replacer_dialog is not None:
            try:
                if self._word_replacer_dialog.winfo_exists():
                    self._word_replacer_dialog.destroy()
            except Exception:
                pass
            self._word_replacer_dialog = None

        self.config_manager.save()
        logger.info("Application exiting.")
        self.destroy()

    def toggle_theme_action(self) -> None:
        """Toggle between dark and light appearance mode instantly."""
        current = ctk.get_appearance_mode().lower()
        new_theme = "light" if current == "dark" else "dark"
        ctk.set_appearance_mode(new_theme)
        self.config.theme = new_theme
        self.home.update_theme_icon(new_theme)
        self.config_manager.save()
        logger.info("Theme toggled to '%s'.", new_theme)

    # ------------------------------------------------------------------
    # Thread-safe event callbacks
    # ------------------------------------------------------------------

    def _on_file_processed_cb(self, count: int, filename: str) -> None:
        """Called from the watcher thread; marshalled to the main thread."""
        self.after(0, lambda: self._update_ui_file(count, filename))

    def _on_error_cb(self, message: str) -> None:
        """Called from the watcher thread; marshalled to the main thread."""
        self.after(0, lambda: self._show_processing_error(message))

    def _update_ui_file(self, count: int, filename: str) -> None:
        """Update counter and status bar on the main thread."""
        self.home.update_counter(count, filename)
        self.home.set_status_bar(f"Saved:  {filename}")

    def _show_processing_error(self, message: str) -> None:
        """Display a processing error and reset the status indicator."""
        self.home.set_status("error")
        messagebox.showerror("Processing Error", message, parent=self)
        # Restore the correct status after the user dismisses the dialog
        if self.session_manager.is_active:
            self.home.set_status("watching")
        else:
            self.home.set_status("idle")

    # ------------------------------------------------------------------
    # Settings save callback
    # ------------------------------------------------------------------

    def _on_settings_saved(self, new_config: AppConfig) -> None:
        """Apply and persist updated settings from the Settings dialog."""
        self.config = new_config
        self.config_manager.update(new_config)
        ctk.set_appearance_mode(new_config.theme)
        self.home.update_theme_icon(new_config.theme)
        logger.info("Settings updated and saved.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Launch the Screenshot Organizer application."""
    app = ScreenshotOrganizerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
