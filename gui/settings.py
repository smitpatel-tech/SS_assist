"""Settings Dialog for Screenshot Organizer."""

import tkinter as tk
import tkinter.filedialog as fd
from copy import deepcopy
from dataclasses import asdict
from typing import Callable

import customtkinter as ctk

from core.config import AppConfig


class SettingsDialog(ctk.CTkToplevel):
    """Modal dialog for editing application preferences.

    Args:
        parent: Parent CTk window.
        config: The current :class:`~core.config.AppConfig` to pre-populate
            form fields.
        on_save: Callback invoked with the updated :class:`~core.config.AppConfig`
            when the user clicks **Save Settings**.
    """

    def __init__(
        self,
        parent: ctk.CTk,
        config: AppConfig,
        on_save: Callable[[AppConfig], None],
    ) -> None:
        super().__init__(parent)

        self._original = config
        self._on_save = on_save

        self.title("Settings — Screenshot Organizer")
        self.geometry("540x460")
        self.resizable(False, False)

        self._build_ui()
        self.after(50, self._center_and_lift)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)

        # Title
        ctk.CTkLabel(
            self,
            text="Settings",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).grid(row=0, column=0, padx=24, pady=(24, 2), sticky="w")

        ctk.CTkLabel(
            self,
            text="Configure application preferences",
            font=ctk.CTkFont(size=12),
            text_color=("#64748b", "#94a3b8"),
        ).grid(row=1, column=0, padx=24, pady=(0, 16), sticky="w")

        # ── Preferences card ──────────────────────────────────────────
        card = ctk.CTkFrame(self, corner_radius=12)
        card.grid(row=2, column=0, padx=24, pady=(0, 16), sticky="ew")
        card.grid_columnconfigure(1, weight=1)

        # Watch Folder
        ctk.CTkLabel(
            card,
            text="Watch Folder",
            font=ctk.CTkFont(size=13),
        ).grid(row=0, column=0, padx=(16, 8), pady=(16, 8), sticky="w")

        self._watch_entry = ctk.CTkEntry(card, height=34, corner_radius=8)
        self._watch_entry.insert(0, self._original.watch_folder)
        self._watch_entry.grid(row=0, column=1, padx=(0, 8), pady=(16, 8), sticky="ew")

        ctk.CTkButton(
            card,
            text="Browse",
            width=78,
            height=34,
            corner_radius=8,
            command=self._browse_watch,
        ).grid(row=0, column=2, padx=(0, 16), pady=(16, 8))

        # Default Prefix
        ctk.CTkLabel(
            card,
            text="Default Prefix",
            font=ctk.CTkFont(size=13),
        ).grid(row=1, column=0, padx=(16, 8), pady=8, sticky="w")

        self._prefix_entry = ctk.CTkEntry(card, height=34, corner_radius=8)
        self._prefix_entry.insert(0, self._original.default_prefix)
        self._prefix_entry.grid(row=1, column=1, columnspan=2, padx=(0, 16), pady=8, sticky="ew")

        # Theme
        ctk.CTkLabel(
            card,
            text="Theme",
            font=ctk.CTkFont(size=13),
        ).grid(row=2, column=0, padx=(16, 8), pady=8, sticky="w")

        self._theme_var = ctk.StringVar(
            value=self._original.theme.capitalize()
        )
        ctk.CTkOptionMenu(
            card,
            values=["Dark", "Light", "System"],
            variable=self._theme_var,
            height=34,
            corner_radius=8,
        ).grid(row=2, column=1, columnspan=2, padx=(0, 16), pady=8, sticky="ew")

        # Analytics
        ctk.CTkLabel(
            card,
            text="Analytics",
            font=ctk.CTkFont(size=13),
        ).grid(row=3, column=0, padx=(16, 8), pady=(8, 16), sticky="w")

        self._analytics_var = ctk.BooleanVar(value=self._original.analytics_enabled)
        analytics_frame = ctk.CTkFrame(card, fg_color="transparent")
        analytics_frame.grid(
            row=3, column=1, columnspan=2, padx=(0, 16), pady=(8, 16), sticky="ew"
        )
        ctk.CTkSwitch(
            analytics_frame,
            text="Send anonymous usage statistics",
            variable=self._analytics_var,
            font=ctk.CTkFont(size=12),
        ).pack(side="left")

        # ── Info label ────────────────────────────────────────────────
        ctk.CTkLabel(
            self,
            text="ℹ  Changes to Theme and Analytics take effect on next launch.",
            font=ctk.CTkFont(size=11),
            text_color=("#94a3b8", "#64748b"),
        ).grid(row=3, column=0, padx=24, pady=(0, 12), sticky="w")

        # ── Action buttons ────────────────────────────────────────────
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=4, column=0, padx=24, pady=(0, 24), sticky="ew")
        btn_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            btn_frame,
            text="Cancel",
            height=40,
            corner_radius=10,
            fg_color=("#e2e8f0", "#1e293b"),
            hover_color=("#cbd5e1", "#334155"),
            text_color=("#1e293b", "#e2e8f0"),
            command=self.destroy,
        ).grid(row=0, column=0, padx=(0, 8), sticky="ew")

        ctk.CTkButton(
            btn_frame,
            text="Save Settings",
            height=40,
            corner_radius=10,
            command=self._save,
        ).grid(row=0, column=1, padx=(8, 0), sticky="ew")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _browse_watch(self) -> None:
        """Open a directory picker for the watch folder."""
        folder = fd.askdirectory(
            title="Select Screenshots Folder to Watch",
            initialdir=self._watch_entry.get() or None,
        )
        if folder:
            self._watch_entry.delete(0, tk.END)
            self._watch_entry.insert(0, folder)

    def _save(self) -> None:
        """Validate and persist the updated settings."""
        watch_folder = self._watch_entry.get().strip()
        prefix = self._prefix_entry.get().strip() or "Step_"
        theme = self._theme_var.get().lower()
        analytics_enabled = self._analytics_var.get()

        new_config = AppConfig(
            watch_folder=watch_folder or self._original.watch_folder,
            last_dest_folder=self._original.last_dest_folder,
            default_prefix=prefix,
            theme=theme,
            last_session_name=self._original.last_session_name,
            analytics_enabled=analytics_enabled,
        )
        self._on_save(new_config)
        self.destroy()

    def _center_and_lift(self) -> None:
        """Bring the dialog to the front."""
        self.lift()
        self.focus_force()
