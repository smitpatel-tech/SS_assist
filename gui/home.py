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

# ---------------------------------------------------------------------------
# Color palette — (light_mode, dark_mode) for every custom surface
# ---------------------------------------------------------------------------
# Header
_HDR_BG          = ("#ffffff", "#0a0f1a")
_HDR_TITLE       = ("#0f172a", "#e2e8f0")
_HDR_BORDER      = ("#e2e8f0", "#1e293b")   # 1-px bottom separator drawn via a thin frame
# Status pill inside header
_PILL_BG         = ("#f1f5f9", "#1e293b")
_PILL_STATUS_TXT = ("#475569", "#94a3b8")
# Theme toggle button inside header
_TOGGLE_BG       = ("#e2e8f0", "#1e293b")
_TOGGLE_HOVER    = ("#cbd5e1", "#334155")
_TOGGLE_TXT      = ("#0f172a", "#e2e8f0")
# Card section labels (small caps)
_CAPS_LABEL      = ("#64748b", "#64748b")
# Counter
_COUNTER_TXT     = ("#0f172a", "#e2e8f0")
# Last-file muted text
_MUTED_TXT       = ("#94a3b8", "#4b5563")
# Status bar
_STATUS_BAR_BG   = ("#f8fafc", "#0a0f1a")
_STATUS_BAR_TXT  = ("#64748b", "#475569")


class HomeFrame(ctk.CTkFrame):
    """Full-screen main view containing all controls.

    Args:
        parent: Root CTk window.
        app: Application controller (:class:`~app.ScreenshotOrganizerApp`).\
    """

    def __init__(self, parent: ctk.CTk, app: "ScreenshotOrganizerApp") -> None:
        super().__init__(parent, corner_radius=0, fg_color="transparent")
        self._app = app
        self._current_layout_mode: Optional[str] = None
        self._resize_timer: Optional[str] = None
        self._build_ui()
        self._restore_state()
        self.bind("<Configure>", self._on_configure)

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
        # Outer header frame
        header = ctk.CTkFrame(
            self,
            corner_radius=0,
            height=68,
            fg_color=_HDR_BG,
        )
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)
        header.grid_propagate(False)

        # Thin bottom border line (gives light mode a clean edge)
        border = ctk.CTkFrame(
            self,
            corner_radius=0,
            height=1,
            fg_color=_HDR_BORDER,
        )
        border.grid(row=0, column=0, sticky="sew")

        # Camera emoji icon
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
            text_color=_HDR_TITLE,
        ).grid(row=0, column=1, padx=4, pady=14, sticky="w")

        # ── Right-side controls ───────────────────────────────────────
        right = ctk.CTkFrame(header, fg_color="transparent")
        right.grid(row=0, column=2, padx=(6, 16), pady=14)

        # Theme toggle button (☀️ / 🌙)
        current_theme = ctk.get_appearance_mode()
        toggle_icon = "☀️" if current_theme.lower() == "dark" else "🌙"
        self._theme_btn = ctk.CTkButton(
            right,
            text=toggle_icon,
            width=36,
            height=32,
            corner_radius=8,
            fg_color=_TOGGLE_BG,
            hover_color=_TOGGLE_HOVER,
            text_color=_TOGGLE_TXT,
            font=ctk.CTkFont(size=16),
            command=self._app.toggle_theme_action,
        )
        self._theme_btn.grid(row=0, column=0, padx=(0, 8))

        # Status pill
        status_pill = ctk.CTkFrame(
            right,
            fg_color=_PILL_BG,
            corner_radius=20,
        )
        status_pill.grid(row=0, column=1)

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
            text_color=_PILL_STATUS_TXT,
        )
        self._status_text.grid(row=0, column=1, padx=(0, 12), pady=6)

    # ── Scrollable content area ──────────────────────────────────────────

    DESKTOP_BREAKPOINT = 860

    def _build_content(self) -> None:
        self._content_scroll = ctk.CTkScrollableFrame(
            self,
            corner_radius=0,
            fg_color="transparent",
        )
        self._content_scroll.grid(row=1, column=0, sticky="nsew")
        self._content_scroll.grid_columnconfigure(0, weight=1)
        try:
            self._content_scroll._parent_canvas.configure(yscrollincrement=4)
        except Exception:
            pass

        # Centering wrapper frame inside scrollable frame to ensure desktop proportionality
        self._container = ctk.CTkFrame(
            self._content_scroll,
            fg_color="transparent",
        )
        self._container.pack(fill="both", expand=True, padx=20, pady=12)

        self._build_config_card(self._container)
        self._build_stats_card(self._container)
        self._build_buttons_card(self._container)

        self._apply_layout("compact")

    def _on_configure(self, event: tk.Event) -> None:
        """Handle window resize to dynamically switch between compact and desktop layouts."""
        if event.widget != self:
            return
        if self._resize_timer:
            self.after_cancel(self._resize_timer)
        self._resize_timer = self.after(30, lambda: self._handle_resize(event.width))

    def _handle_resize(self, width: int) -> None:
        self._resize_timer = None
        target_mode = "desktop" if width >= self.DESKTOP_BREAKPOINT else "compact"

        # Constrain max width on large desktop/maximized screens
        if target_mode == "desktop":
            max_w = 1120
            side_pad = max(24, (width - max_w) // 2)
            self._container.pack_configure(padx=side_pad, pady=16)
        else:
            self._container.pack_configure(padx=20, pady=12)

        if target_mode != self._current_layout_mode:
            self._apply_layout(target_mode)

    def _apply_layout(self, mode: str) -> None:
        """Arrange cards in a 2-column desktop dashboard or 1-column compact stack."""
        self._current_layout_mode = mode

        self._config_card.grid_forget()
        self._stats_card.grid_forget()
        self._buttons_card.grid_forget()

        if mode == "desktop":
            # ── 2-Column Desktop Dashboard Layout ────────────────────────
            # Left: Configuration (session inputs, naturally sized)
            # Right: Live Counter on top, Action Controls on bottom
            self._container.grid_columnconfigure(0, weight=1, uniform="dash_col")
            self._container.grid_columnconfigure(1, weight=1, uniform="dash_col")
            self._container.grid_rowconfigure(0, weight=0)
            self._container.grid_rowconfigure(1, weight=0)
            self._container.grid_rowconfigure(2, weight=0)

            self._config_card.grid(
                row=0, column=0, rowspan=2, padx=(0, 10), pady=0, sticky="nsew"
            )
            self._stats_card.grid(
                row=0, column=1, padx=(10, 0), pady=(0, 10), sticky="ew"
            )
            self._buttons_card.grid(
                row=1, column=1, padx=(10, 0), pady=0, sticky="ew"
            )
        else:
            # ── 1-Column Compact Stacked Layout ──────────────────────────
            self._container.grid_columnconfigure(0, weight=1, uniform="")
            self._container.grid_columnconfigure(1, weight=0, uniform="")
            self._container.grid_rowconfigure(0, weight=0)
            self._container.grid_rowconfigure(1, weight=0)
            self._container.grid_rowconfigure(2, weight=0)

            self._config_card.grid(
                row=0, column=0, rowspan=1, padx=0, pady=(0, 10), sticky="ew"
            )
            self._stats_card.grid(
                row=1, column=0, rowspan=1, padx=0, pady=(0, 10), sticky="ew"
            )
            self._buttons_card.grid(
                row=2, column=0, rowspan=1, padx=0, pady=0, sticky="ew"
            )

    # ── Session configuration card ───────────────────────────────────────

    def _build_config_card(self, parent: ctk.CTkFrame) -> None:
        self._config_card = ctk.CTkFrame(parent, corner_radius=14)
        self._config_card.grid_columnconfigure(1, weight=1)
        card = self._config_card

        # Card header label
        ctk.CTkLabel(
            card,
            text="SESSION CONFIGURATION",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=_CAPS_LABEL,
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
            row=1, column=1, columnspan=2, padx=(0, 18), pady=(6, 2), sticky="ew"
        )
        self.session_name_entry.bind("<KeyRelease>", self._check_session_conflict)

        # Inline warning for existing session name
        self._session_warn_label = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(size=11),
            text_color=("#0284c7", "#38bdf8"),  # info blue
            anchor="w"
        )
        self._session_warn_label.grid(row=2, column=1, columnspan=2, padx=0, pady=(0, 4), sticky="w")

        # ── Destination Folder ────────────────────────────────────────
        ctk.CTkLabel(
            card,
            text="Destination",
            font=ctk.CTkFont(size=13),
        ).grid(row=3, column=0, padx=(18, 10), pady=8, sticky="w")

        self.dest_entry = ctk.CTkEntry(
            card,
            placeholder_text="Select a destination folder…",
            height=38,
            corner_radius=9,
            font=ctk.CTkFont(size=13),
        )
        self.dest_entry.grid(row=3, column=1, padx=(0, 8), pady=8, sticky="ew")
        self.dest_entry.bind("<KeyRelease>", self._check_session_conflict)

        ctk.CTkButton(
            card,
            text="Browse",
            width=84,
            height=38,
            corner_radius=9,
            command=self._browse_folder,
        ).grid(row=3, column=2, padx=(0, 18), pady=8)

        # ── Inline warning banner (hidden until needed) ───────────────
        # Outer frame — amber tinted background
        self._warn_frame = ctk.CTkFrame(
            card,
            corner_radius=8,
            fg_color=("#fffbeb", "#1c1700"),       # amber-50 / near-black amber
            border_color=("#f59e0b", "#92400e"),   # amber-400 / amber-800
            border_width=1,
        )
        # Don't grid it yet — shown only when needed

        # Left accent strip
        ctk.CTkFrame(
            self._warn_frame,
            width=4,
            corner_radius=0,
            fg_color=("#f59e0b", "#d97706"),
        ).pack(side="left", fill="y", padx=(0, 10))

        # Text container
        _txt = ctk.CTkFrame(self._warn_frame, fg_color="transparent")
        _txt.pack(side="left", fill="both", expand=True, pady=8)

        # Line 1: icon + bold heading
        _head = ctk.CTkFrame(_txt, fg_color="transparent")
        _head.pack(anchor="w")
        ctk.CTkLabel(
            _head,
            text="⚠",
            font=ctk.CTkFont(size=13),
            text_color=("#b45309", "#fbbf24"),
        ).pack(side="left", padx=(0, 4))
        ctk.CTkLabel(
            _head,
            text="Wrong destination — this folder is inside Screenshots",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#92400e", "#fbbf24"),
        ).pack(side="left")

        # Line 2: instruction
        ctk.CTkLabel(
            _txt,
            text="Create a new folder in Documents or Desktop and select that instead.",
            font=ctk.CTkFont(size=11),
            text_color=("#a16207", "#d97706"),
        ).pack(anchor="w", pady=(2, 0))

        # ── Prefix ───────────────────────────────────────────────────
        ctk.CTkLabel(
            card,
            text="Prefix",
            font=ctk.CTkFont(size=13),
        ).grid(row=5, column=0, padx=(18, 10), pady=(8, 18), sticky="w")

        self.prefix_entry = ctk.CTkEntry(
            card,
            placeholder_text="Step_",
            height=38,
            corner_radius=9,
            font=ctk.CTkFont(size=13),
        )
        self.prefix_entry.grid(
            row=5, column=1, columnspan=2, padx=(0, 18), pady=(8, 18), sticky="ew"
        )

    # ── Stats card ───────────────────────────────────────────────────────

    def _build_stats_card(self, parent: ctk.CTkFrame) -> None:
        self._stats_card = ctk.CTkFrame(parent, corner_radius=14)
        self._stats_card.grid_columnconfigure(0, weight=1)
        card = self._stats_card

        ctk.CTkLabel(
            card,
            text="SCREENSHOTS CAPTURED",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=_CAPS_LABEL,
        ).grid(row=0, column=0, padx=18, pady=(18, 4))

        self._counter_label = ctk.CTkLabel(
            card,
            text="000",
            font=ctk.CTkFont(size=56, weight="bold"),
            text_color=_COUNTER_TXT,
        )
        self._counter_label.grid(row=1, column=0, padx=18, pady=(0, 4))

        self._last_file_label = ctk.CTkLabel(
            card,
            text="No files processed yet",
            font=ctk.CTkFont(size=12),
            text_color=_MUTED_TXT,
        )
        self._last_file_label.grid(row=2, column=0, padx=18, pady=(0, 18))

    # ── Action buttons card ──────────────────────────────────────────────

    def _build_buttons_card(self, parent: ctk.CTkFrame) -> None:
        self._buttons_card = ctk.CTkFrame(parent, corner_radius=14)
        self._buttons_card.grid_columnconfigure((0, 1), weight=1)
        card = self._buttons_card

        ctk.CTkLabel(
            card,
            text="ACTIONS",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=_CAPS_LABEL,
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
            fg_color=("#cbd5e1", "#1f2937"),
            hover_color=("#94a3b8", "#374151"),
            text_color=("#475569", "#94a3b8"),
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

        self.word_replacer_btn = ctk.CTkButton(
            card,
            text="📄   Replace in Word",
            **_secondary_style,
            command=self._app.open_word_replacer_action,
        )
        self.word_replacer_btn.grid(row=2, column=1, padx=(6, 18), pady=4, sticky="ew")

        ctk.CTkButton(
            card,
            text="⚙   Settings",
            **_secondary_style,
            command=self._app.open_settings_action,
        ).grid(row=3, column=0, padx=(18, 6), pady=4, sticky="ew")

        ctk.CTkButton(
            card,
            text="ℹ   About",
            **_secondary_style,
            command=self._app.open_about_action,
        ).grid(row=3, column=1, padx=(6, 18), pady=4, sticky="ew")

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
        ).grid(row=4, column=0, columnspan=2, padx=18, pady=(4, 18), sticky="ew")

    # ── Status bar ───────────────────────────────────────────────────────

    def _build_status_bar(self) -> None:
        bar = ctk.CTkFrame(
            self,
            corner_radius=0,
            height=30,
            fg_color=_STATUS_BAR_BG,
        )
        bar.grid(row=2, column=0, sticky="ew")
        bar.grid_propagate(False)

        self._status_bar_label = ctk.CTkLabel(
            bar,
            text=f"Ready  •  Screenshot Organizer v{_APP_VERSION}",
            font=ctk.CTkFont(size=11),
            text_color=_STATUS_BAR_TXT,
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

    def update_theme_icon(self, theme: str) -> None:
        """Update the ☀️/🌙 toggle button icon to reflect the current theme.

        Args:
            theme: ``"dark"`` or ``"light"``.
        """
        icon = "☀️" if theme.lower() == "dark" else "🌙"
        self._theme_btn.configure(text=icon)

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
        self._check_session_conflict()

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
            self._check_dest_path(folder)

    def _check_dest_path(self, folder: str) -> None:
        """Show or hide the inline warning banner based on whether *folder*
        is inside the watch folder.

        Args:
            folder: The path the user just selected as the destination base.
        """
        try:
            from pathlib import Path
            watch = Path(self._app.config.watch_folder).resolve()
            chosen = Path(folder).resolve()
            is_inside = (chosen == watch) or (watch in chosen.parents)
            if is_inside:
                # Slide the warning banner into row=4
                self._warn_frame.grid(
                    row=4, column=0, columnspan=3,
                    padx=(14, 14), pady=(0, 6), sticky="ew"
                )
            else:
                self._warn_frame.grid_remove()
        except Exception:
            self._warn_frame.grid_remove()

        self._check_session_conflict()

    def _check_session_conflict(self, event=None) -> None:
        """Check if the session folder already exists and warn the user."""
        session_name = self.get_session_name()
        dest_str = self.get_dest_folder()
        if not session_name or not dest_str:
            self._session_warn_label.configure(text="")
            return

        try:
            from pathlib import Path
            dest_path = Path(dest_str)
            if dest_path.is_dir():
                target_folder = dest_path / session_name
                if target_folder.exists() and target_folder.is_dir():
                    count = len(list(target_folder.glob("*.*")))
                    self._session_warn_label.configure(
                        text=f"ℹ  Folder already exists (contains {count} file{'s' if count != 1 else ''}). New files will be added to it."
                    )
                else:
                    self._session_warn_label.configure(text="")
            else:
                self._session_warn_label.configure(text="")
        except Exception:
            self._session_warn_label.configure(text="")

    def _restore_state(self) -> None:
        """Pre-populate fields from the last saved configuration."""
        cfg = self._app.config
        if cfg.last_dest_folder:
            self.set_dest_folder(cfg.last_dest_folder)
            self._check_dest_path(cfg.last_dest_folder)
        # We intentionally DO NOT restore last_session_name so it stays blank
        self.prefix_entry.insert(0, cfg.default_prefix)
