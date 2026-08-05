"""Main Home Frame — primary view of Screenshot Organizer.

All user interactions originate here.  Business logic is delegated to
the :class:`~app.ScreenshotOrganizerApp` controller via the ``app``
reference passed on construction.
"""

import tkinter as tk
import tkinter.filedialog as fd
from typing import TYPE_CHECKING

import customtkinter as ctk

if TYPE_CHECKING:
    from app import ScreenshotOrganizerApp

# ---------------------------------------------------------------------------
# Status palette  (dot-color, label-text)
# ---------------------------------------------------------------------------
_STATUS = {
    "idle":     ("#6b7280", "Idle"),
    "watching": ("#22c55e", "Watching…"),
    "error":    ("#ef4444", "Error"),
}

_APP_VERSION = "1.0.0"


class HomeFrame(ctk.CTkFrame):
    """Full-screen main view containing all controls.

    Args:
        parent: Root CTk window.
        app: Application controller (:class:`~app.ScreenshotOrganizerApp`).
    """

    def __init__(self, parent: ctk.CTk, app: "ScreenshotOrganizerApp") -> None:
        super().__init__(parent, corner_radius=0, fg_color="transparent")
        self._app = app
        self._build_ui()
        self._restore_state()

    # ------------------------------------------------------------------
    # Build UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)  # content area expands

        self._build_header()
        self._build_content()
        self._build_status_bar()

    # ── Header ──────────────────────────────────────────────────────────

    def _build_header(self) -> None:
        header = ctk.CTkFrame(
            self,
            corner_radius=0,
            height=68,
            fg_color=("#1e293b", "#0a0f1a"),
        )
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)
        header.grid_propagate(False)

        # Camera emoji as the app icon
        ctk.CTkLabel(
            header,
            text="📸",
            font=ctk.CTkFont(size=30),
        ).grid(row=0, column=0, padx=(20, 6), pady=14)

        # App title
        ctk.CTkLabel(
            header,
            text="Screenshot Organizer",
            font=ctk.CTkFont(size=19, weight="bold"),
            text_color=("#f1f5f9", "#e2e8f0"),
        ).grid(row=0, column=1, padx=4, pady=14, sticky="w")

        # Status indicator (right side)
        status_pill = ctk.CTkFrame(
            header,
            fg_color=("#0f172a", "#111827"),
            corner_radius=20,
        )
        status_pill.grid(row=0, column=2, padx=(6, 20), pady=18)

        self._status_dot = ctk.CTkLabel(
            status_pill,
            text="●",
            font=ctk.CTkFont(size=12),
            text_color="#6b7280",
        )
        self._status_dot.grid(row=0, column=0, padx=(10, 3), pady=6)

        self._status_text = ctk.CTkLabel(
            status_pill,
            text="Idle",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#94a3b8", "#64748b"),
        )
        self._status_text.grid(row=0, column=1, padx=(0, 12), pady=6)

    # ── Scrollable content area ──────────────────────────────────────────

    def _build_content(self) -> None:
        content = ctk.CTkScrollableFrame(
            self,
            corner_radius=0,
            fg_color="transparent",
        )
        content.grid(row=1, column=0, sticky="nsew")
        content.grid_columnconfigure(0, weight=1)

        self._build_config_card(content)
        self._build_stats_card(content)
        self._build_buttons_card(content)

    # ── Session configuration card ───────────────────────────────────────

    def _build_config_card(self, parent: ctk.CTkScrollableFrame) -> None:
        card = ctk.CTkFrame(parent, corner_radius=14)
        card.grid(row=0, column=0, padx=24, pady=(24, 10), sticky="ew")
        card.grid_columnconfigure(1, weight=1)

        # Card header label
        ctk.CTkLabel(
            card,
            text="SESSION CONFIGURATION",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=("#94a3b8", "#475569"),
        ).grid(row=0, column=0, columnspan=3, padx=18, pady=(18, 6), sticky="w")

        # ── Session Name ─────────────────────────────────────────────
        ctk.CTkLabel(
            card,
            text="Session Name",
            font=ctk.CTkFont(size=13),
        ).grid(row=1, column=0, padx=(18, 10), pady=(6, 8), sticky="w")

        self.session_name_entry = ctk.CTkEntry(
            card,
            placeholder_text="e.g.  DBMS Practical 5",
            height=38,
            corner_radius=9,
            font=ctk.CTkFont(size=13),
        )
        self.session_name_entry.grid(
            row=1, column=1, columnspan=2, padx=(0, 18), pady=(6, 8), sticky="ew"
        )

        # ── Destination Folder ────────────────────────────────────────
        ctk.CTkLabel(
            card,
            text="Destination",
            font=ctk.CTkFont(size=13),
        ).grid(row=2, column=0, padx=(18, 10), pady=8, sticky="w")

        self.dest_entry = ctk.CTkEntry(
            card,
            placeholder_text="Select a destination folder…",
            height=38,
            corner_radius=9,
            font=ctk.CTkFont(size=13),
        )
        self.dest_entry.grid(row=2, column=1, padx=(0, 8), pady=8, sticky="ew")

        ctk.CTkButton(
            card,
            text="Browse",
            width=84,
            height=38,
            corner_radius=9,
            command=self._browse_folder,
        ).grid(row=2, column=2, padx=(0, 18), pady=8)

        # ── Prefix ───────────────────────────────────────────────────
        ctk.CTkLabel(
            card,
            text="Prefix",
            font=ctk.CTkFont(size=13),
        ).grid(row=3, column=0, padx=(18, 10), pady=(8, 18), sticky="w")

        self.prefix_entry = ctk.CTkEntry(
            card,
            placeholder_text="Step_",
            height=38,
            corner_radius=9,
            font=ctk.CTkFont(size=13),
        )
        self.prefix_entry.grid(
            row=3, column=1, columnspan=2, padx=(0, 18), pady=(8, 18), sticky="ew"
        )

    # ── Stats card ───────────────────────────────────────────────────────

    def _build_stats_card(self, parent: ctk.CTkScrollableFrame) -> None:
        card = ctk.CTkFrame(parent, corner_radius=14)
        card.grid(row=1, column=0, padx=24, pady=(0, 10), sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text="SCREENSHOTS CAPTURED",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=("#94a3b8", "#475569"),
        ).grid(row=0, column=0, padx=18, pady=(18, 4))

        self._counter_label = ctk.CTkLabel(
            card,
            text="000",
            font=ctk.CTkFont(size=56, weight="bold"),
            text_color=("#1e293b", "#e2e8f0"),
        )
        self._counter_label.grid(row=1, column=0, padx=18, pady=(0, 4))

        self._last_file_label = ctk.CTkLabel(
            card,
            text="No files processed yet",
            font=ctk.CTkFont(size=12),
            text_color=("#94a3b8", "#4b5563"),
        )
        self._last_file_label.grid(row=2, column=0, padx=18, pady=(0, 18))

    # ── Action buttons card ──────────────────────────────────────────────

    def _build_buttons_card(self, parent: ctk.CTkScrollableFrame) -> None:
        card = ctk.CTkFrame(parent, corner_radius=14)
        card.grid(row=2, column=0, padx=24, pady=(0, 24), sticky="ew")
        card.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            card,
            text="ACTIONS",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=("#94a3b8", "#475569"),
        ).grid(row=0, column=0, columnspan=2, padx=18, pady=(18, 10), sticky="w")

        # ── Primary actions (Start / Stop) ────────────────────────────
        self.start_btn = ctk.CTkButton(
            card,
            text="▶   Start Session",
            height=44,
            corner_radius=11,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#1d4ed8",
            hover_color="#1e40af",
            command=self._app.start_session_action,
        )
        self.start_btn.grid(row=1, column=0, padx=(18, 6), pady=4, sticky="ew")

        self.stop_btn = ctk.CTkButton(
            card,
            text="■   Stop Session",
            height=44,
            corner_radius=11,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=("#374151", "#1f2937"),
            hover_color=("#4b5563", "#374151"),
            state="disabled",
            command=self._app.stop_session_action,
        )
        self.stop_btn.grid(row=1, column=1, padx=(6, 18), pady=4, sticky="ew")

        # ── Secondary actions ─────────────────────────────────────────
        _secondary_style = {
            "height": 38,
            "corner_radius": 11,
            "font": ctk.CTkFont(size=13),
            "fg_color": ("#e2e8f0", "#1e293b"),
            "hover_color": ("#cbd5e1", "#334155"),
            "text_color": ("#1e293b", "#e2e8f0"),
        }

        self.open_folder_btn = ctk.CTkButton(
            card,
            text="📂   Open Folder",
            **_secondary_style,
            command=self._app.open_folder_action,
        )
        self.open_folder_btn.grid(row=2, column=0, padx=(18, 6), pady=4, sticky="ew")

        ctk.CTkButton(
            card,
            text="⚙   Settings",
            **_secondary_style,
            command=self._app.open_settings_action,
        ).grid(row=2, column=1, padx=(6, 18), pady=4, sticky="ew")

        ctk.CTkButton(
            card,
            text="ℹ   About",
            **_secondary_style,
            command=self._app.open_about_action,
        ).grid(row=3, column=0, padx=(18, 6), pady=(4, 18), sticky="ew")

        # Exit button uses a distinct danger colour
        ctk.CTkButton(
            card,
            text="✕   Exit",
            height=38,
            corner_radius=11,
            font=ctk.CTkFont(size=13),
            fg_color=("#fee2e2", "#450a0a"),
            hover_color=("#fca5a5", "#7f1d1d"),
            text_color=("#991b1b", "#fca5a5"),
            command=self._app.exit_action,
        ).grid(row=3, column=1, padx=(6, 18), pady=(4, 18), sticky="ew")

    # ── Status bar ───────────────────────────────────────────────────────

    def _build_status_bar(self) -> None:
        bar = ctk.CTkFrame(
            self,
            corner_radius=0,
            height=30,
            fg_color=("#f1f5f9", "#0a0f1a"),
        )
        bar.grid(row=2, column=0, sticky="ew")
        bar.grid_propagate(False)

        self._status_bar_label = ctk.CTkLabel(
            bar,
            text=f"Ready  •  Screenshot Organizer v{_APP_VERSION}",
            font=ctk.CTkFont(size=11),
            text_color=("#64748b", "#475569"),
        )
        self._status_bar_label.pack(side="left", padx=16, pady=5)

    # ------------------------------------------------------------------
    # Public update methods (called from App on the main thread)
    # ------------------------------------------------------------------

    def set_status(self, state: str) -> None:
        """Update the header status indicator.

        Args:
            state: One of ``"idle"``, ``"watching"``, or ``"error"``.
        """
        color, text = _STATUS.get(state, _STATUS["idle"])
        self._status_dot.configure(text_color=color)
        self._status_text.configure(text=text)

    def update_counter(self, count: int, filename: str) -> None:
        """Refresh the large screenshot counter and last-filename label.

        Args:
            count: New total file count.
            filename: Name of the most recently processed file.
        """
        self._counter_label.configure(text=f"{count:03d}")
        self._last_file_label.configure(text=f"Last saved:  {filename}")

    def reset_counter(self) -> None:
        """Reset the counter display to ``000``."""
        self._counter_label.configure(text="000")
        self._last_file_label.configure(text="No files processed yet")

    def set_session_active(self, active: bool) -> None:
        """Toggle controls to reflect whether a session is running.

        Args:
            active: ``True`` when a session is running, ``False`` when idle.
        """
        if active:
            self.start_btn.configure(state="disabled")
            self.stop_btn.configure(state="normal")
            self.set_status("watching")
        else:
            self.start_btn.configure(state="normal")
            self.stop_btn.configure(state="disabled")
            self.set_status("idle")

    def set_status_bar(self, text: str) -> None:
        """Update the bottom status bar message.

        Args:
            text: Message to display.
        """
        self._status_bar_label.configure(text=text)

    # ------------------------------------------------------------------
    # Field accessors
    # ------------------------------------------------------------------

    def get_session_name(self) -> str:
        """Return the trimmed session name from the entry field."""
        return self.session_name_entry.get().strip()

    def get_dest_folder(self) -> str:
        """Return the trimmed destination folder path from the entry field."""
        return self.dest_entry.get().strip()

    def get_prefix(self) -> str:
        """Return the trimmed prefix, defaulting to ``"Step_"`` if blank."""
        return self.prefix_entry.get().strip() or "Step_"

    def set_dest_folder(self, path: str) -> None:
        """Programmatically set the destination folder entry.

        Args:
            path: Folder path string.
        """
        self.dest_entry.delete(0, tk.END)
        self.dest_entry.insert(0, path)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _browse_folder(self) -> None:
        """Open a directory picker and populate the destination entry."""
        current = self.dest_entry.get().strip() or None
        folder = fd.askdirectory(
            title="Select Destination Folder",
            initialdir=current,
        )
        if folder:
            self.set_dest_folder(folder)

    def _restore_state(self) -> None:
        """Pre-populate fields from the last saved configuration."""
        cfg = self._app.config
        if cfg.last_dest_folder:
            self.set_dest_folder(cfg.last_dest_folder)
        if cfg.last_session_name:
            self.session_name_entry.insert(0, cfg.last_session_name)
        self.prefix_entry.insert(0, cfg.default_prefix)
