"""About Dialog for Screenshot Organizer."""

import webbrowser

import customtkinter as ctk

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
GITHUB_URL = "https://github.com/yourusername/screenshot-organizer"

_PRIVACY_TEXT = (
    "This application does not collect, store, or transmit\n"
    "any screenshot contents, filenames, or personal data.\n"
    "Anonymous usage statistics are opt-in and disabled by default."
)

_LICENSE_TEXT = "Released under the MIT License."


class AboutDialog(ctk.CTkToplevel):
    """Modal dialog that displays application information.

    Args:
        parent: Parent CTk window.
        version: Application version string to display.
    """

    def __init__(self, parent: ctk.CTk, version: str = "1.0.0") -> None:
        super().__init__(parent)
        self._version = version

        self.title("About — Screenshot Organizer")
        self.geometry("460x530")
        self.resizable(False, False)

        self._build_ui()
        self.after(50, self._center_and_lift)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)

        # App icon
        ctk.CTkLabel(
            self,
            text="📸",
            font=ctk.CTkFont(size=60),
        ).grid(row=0, column=0, pady=(32, 6))

        # App name
        ctk.CTkLabel(
            self,
            text="Screenshot Organizer",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=1, column=0, padx=24, pady=(0, 2))

        # Version
        ctk.CTkLabel(
            self,
            text=f"Version {self._version}",
            font=ctk.CTkFont(size=12),
            text_color=("#64748b", "#94a3b8"),
        ).grid(row=2, column=0, pady=(0, 20))

        # ── Info card ──────────────────────────────────────────────────
        info_card = ctk.CTkFrame(self, corner_radius=12)
        info_card.grid(row=3, column=0, padx=24, pady=(0, 12), sticky="ew")
        info_card.grid_columnconfigure(1, weight=1)

        _info_rows = [
            ("Developer", "Your Name"),
            ("Platform", "Windows 10 / 11"),
            ("License", "MIT License"),
            ("GitHub", "github.com/yourusername/screenshot-organizer"),
        ]
        for i, (label, value) in enumerate(_info_rows):
            pad_top = 16 if i == 0 else 6
            pad_bot = 16 if i == len(_info_rows) - 1 else 6

            ctk.CTkLabel(
                info_card,
                text=label,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=("#64748b", "#94a3b8"),
            ).grid(row=i, column=0, padx=(16, 8), pady=(pad_top, pad_bot), sticky="w")

            ctk.CTkLabel(
                info_card,
                text=value,
                font=ctk.CTkFont(size=12),
                wraplength=240,
                justify="right",
            ).grid(row=i, column=1, padx=(0, 16), pady=(pad_top, pad_bot), sticky="e")

        # ── Privacy notice card ────────────────────────────────────────
        privacy_card = ctk.CTkFrame(
            self,
            corner_radius=12,
            fg_color=("#fef3c7", "#1c1917"),
            border_color=("#fbbf24", "#78350f"),
            border_width=1,
        )
        privacy_card.grid(row=4, column=0, padx=24, pady=(0, 20), sticky="ew")
        privacy_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            privacy_card,
            text="🔒  Privacy Notice",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#92400e", "#fbbf24"),
        ).grid(row=0, column=0, padx=16, pady=(12, 2), sticky="w")

        ctk.CTkLabel(
            privacy_card,
            text=_PRIVACY_TEXT,
            font=ctk.CTkFont(size=11),
            text_color=("#78350f", "#d97706"),
            justify="left",
            wraplength=380,
        ).grid(row=1, column=0, padx=16, pady=(0, 12), sticky="w")

        # ── Buttons ───────────────────────────────────────────────────
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=5, column=0, padx=24, pady=(0, 28), sticky="ew")
        btn_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            btn_frame,
            text="⭐  GitHub",
            height=38,
            corner_radius=10,
            fg_color=("#e2e8f0", "#1e293b"),
            hover_color=("#cbd5e1", "#334155"),
            text_color=("#1e293b", "#e2e8f0"),
            command=lambda: webbrowser.open(GITHUB_URL),
        ).grid(row=0, column=0, padx=(0, 8), sticky="ew")

        ctk.CTkButton(
            btn_frame,
            text="Close",
            height=38,
            corner_radius=10,
            command=self.destroy,
        ).grid(row=0, column=1, padx=(8, 0), sticky="ew")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _center_and_lift(self) -> None:
        """Center the dialog over its parent and bring it to the front."""
        self.lift()
        self.focus_force()
