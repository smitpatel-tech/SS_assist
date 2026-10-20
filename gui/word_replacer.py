"""Word Document Image Replacer Dialog for Screenshot Organizer.

Allows users to:
1. Select a target Word (.docx) document.
2. Select a folder of screenshots/pictures.
3. Handle missing steps seamlessly (e.g. Step 1, 2, 4 if Step 3 was deleted).
4. Reorder pictures interactively via drag-and-drop or Up/Down buttons.
5. Inspect large, clear thumbnails directly in the list.
6. Click any image to open an in-app high-res preview dialog or system viewer.
7. Exclude pictures that were taken by mistake.
8. Preview the exact 1-to-1 mapping before executing.
"""

from __future__ import annotations

import os
import sys
import tkinter as tk
import tkinter.filedialog as fd
import tkinter.messagebox as messagebox
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image

from core.logger import get_logger
from core.word_replacer import (
    WordReplacer,
    get_folder_images,
    natural_sort_key,
)

if TYPE_CHECKING:
    from app import ScreenshotOrganizerApp

logger = get_logger(__name__)

# Assets directory
_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

# Colors matching the application's clean design system
_CAPS_LABEL = ("#64748b", "#94a3b8")
_ROW_BG = ("#f8fafc", "#1e293b")
_ROW_BORDER = ("#e2e8f0", "#334155")
_ROW_HOVER_BORDER = ("#93c5fd", "#3b82f6")
_ROW_DRAG_BG = ("#e0f2fe", "#0c4a6e")
_BADGE_MATCH = ("#dcfce7", "#14532d")
_BADGE_MATCH_TXT = ("#15803d", "#86efac")
_BADGE_UNUSED = ("#f1f5f9", "#334155")
_BADGE_UNUSED_TXT = ("#64748b", "#94a3b8")


# ---------------------------------------------------------------------------
# High-Resolution Image Preview Dialog
# ---------------------------------------------------------------------------


class ImagePreviewDialog(ctk.CTkToplevel):
    """High-resolution full image preview modal with sequence navigation."""

    def __init__(
        self,
        parent: ctk.CTk | ctk.CTkToplevel,
        image_paths: list[Path],
        initial_index: int = 0,
        doc_image_count: int = 0,
    ) -> None:
        super().__init__(parent)
        self.image_paths = image_paths
        self.current_idx = max(0, min(initial_index, len(image_paths) - 1))
        self.doc_image_count = doc_image_count

        self.title("Image Preview — Screenshot Organizer")
        self.geometry("980x720")
        self.minsize(680, 520)
        self.resizable(True, True)
        self._set_window_icon()

        self._current_ctk_img: Optional[ctk.CTkImage] = None
        self._resize_after_id: Optional[str] = None

        self._build_ui()
        self._load_current_image()
        self.after(50, self._center_and_lift)

        # Keyboard shortcuts
        self.bind("<Left>", lambda e: self._prev_image())
        self.bind("<Right>", lambda e: self._next_image())
        self.bind("<Escape>", lambda e: self.destroy())

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ── Header bar ───────────────────────────────────────────────
        header = ctk.CTkFrame(self, height=52, corner_radius=0, fg_color=("gray95", "#0f172a"))
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        header.grid_propagate(False)

        self._title_label = ctk.CTkLabel(
            header,
            text="",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self._title_label.grid(row=0, column=0, padx=18, pady=12, sticky="w")

        self._info_badge = ctk.CTkLabel(
            header,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=("gray40", "gray65"),
        )
        self._info_badge.grid(row=0, column=1, padx=16, pady=12, sticky="e")

        # ── Main image display area ───────────────────────────────────
        self._img_container = ctk.CTkFrame(self, fg_color=("gray90", "#050914"), corner_radius=0)
        self._img_container.grid(row=1, column=0, sticky="nsew")
        self._img_container.grid_columnconfigure(0, weight=1)
        self._img_container.grid_rowconfigure(0, weight=1)

        self._img_label = ctk.CTkLabel(self._img_container, text="")
        self._img_label.grid(row=0, column=0, padx=16, pady=16)

        # Dynamic re-scaling on container resize
        self._img_container.bind("<Configure>", self._on_container_resize)

        # ── Footer controls ──────────────────────────────────────────
        footer = ctk.CTkFrame(self, height=56, corner_radius=0, fg_color=("gray95", "#0f172a"))
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(1, weight=1)
        footer.grid_propagate(False)

        # Left: Prev/Next sequence navigation
        nav_frame = ctk.CTkFrame(footer, fg_color="transparent")
        nav_frame.grid(row=0, column=0, padx=16, pady=10, sticky="w")

        self._prev_btn = ctk.CTkButton(
            nav_frame,
            text="◀ Previous",
            width=94,
            height=34,
            corner_radius=7,
            command=self._prev_image,
        )
        self._prev_btn.pack(side="left", padx=(0, 6))

        self._counter_label = ctk.CTkLabel(
            nav_frame,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self._counter_label.pack(side="left", padx=10)

        self._next_btn = ctk.CTkButton(
            nav_frame,
            text="Next ▶",
            width=94,
            height=34,
            corner_radius=7,
            command=self._next_image,
        )
        self._next_btn.pack(side="left", padx=(6, 0))

        # Right: System viewer & Close
        actions_frame = ctk.CTkFrame(footer, fg_color="transparent")
        actions_frame.grid(row=0, column=2, padx=16, pady=10, sticky="e")

        ctk.CTkButton(
            actions_frame,
            text="📂 Open in Photos",
            width=134,
            height=34,
            corner_radius=7,
            fg_color=("gray85", "gray25"),
            text_color=("gray10", "gray90"),
            command=self._open_in_system_viewer,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions_frame,
            text="Close (Esc)",
            width=90,
            height=34,
            corner_radius=7,
            command=self.destroy,
        ).pack(side="left")

    def _load_current_image(self) -> None:
        if not self.image_paths or not (0 <= self.current_idx < len(self.image_paths)):
            return

        path = self.image_paths[self.current_idx]
        total = len(self.image_paths)

        # Update counter & buttons
        self._counter_label.configure(text=f"{self.current_idx + 1} / {total}")
        self._prev_btn.configure(state="normal" if self.current_idx > 0 else "disabled")
        self._next_btn.configure(state="normal" if self.current_idx < total - 1 else "disabled")

        # Slot text
        if self.doc_image_count > 0:
            if self.current_idx < self.doc_image_count:
                slot_info = f"➔ Replaces Word Image #{self.current_idx + 1}"
            else:
                slot_info = "➔ Unused (not enough slots in Word)"
        else:
            slot_info = ""

        # Read dimensions
        try:
            with Image.open(path) as img:
                w, h = img.size
                size_kb = path.stat().st_size / 1024
                info_text = f"{w} × {h} px  •  {size_kb:.1f} KB   {slot_info}"
        except Exception:
            info_text = slot_info

        self._title_label.configure(text=f"🔍 {path.name}")
        self._info_badge.configure(text=info_text)

        self._render_scaled_image()

    def _render_scaled_image(self) -> None:
        if not self.image_paths or not (0 <= self.current_idx < len(self.image_paths)):
            return

        path = self.image_paths[self.current_idx]
        try:
            cw = self._img_container.winfo_width()
            ch = self._img_container.winfo_height()
            if cw < 50 or ch < 50:
                cw, ch = 920, 560

            avail_w = max(200, cw - 40)
            avail_h = max(200, ch - 40)

            with Image.open(path) as img:
                img_copy = img.copy()
                img_copy.thumbnail((avail_w, avail_h), Image.Resampling.LANCZOS)
                self._current_ctk_img = ctk.CTkImage(
                    light_image=img_copy, dark_image=img_copy, size=img_copy.size
                )
                self._img_label.configure(image=self._current_ctk_img)
        except Exception as exc:
            logger.warning("Could not render image preview: %s", exc)

    def _on_container_resize(self, event: tk.Event) -> None:
        if self._resize_after_id:
            self.after_cancel(self._resize_after_id)
        self._resize_after_id = self.after(80, self._render_scaled_image)

    def _prev_image(self) -> None:
        if self.current_idx > 0:
            self.current_idx -= 1
            self._load_current_image()

    def _next_image(self) -> None:
        if self.current_idx < len(self.image_paths) - 1:
            self.current_idx += 1
            self._load_current_image()

    def _open_in_system_viewer(self) -> None:
        if 0 <= self.current_idx < len(self.image_paths):
            try:
                os.startfile(str(self.image_paths[self.current_idx]))
            except OSError as exc:
                messagebox.showerror("Cannot Open", f"Failed to open in viewer:\n{exc}", parent=self)

    def _center_and_lift(self) -> None:
        try:
            self.update_idletasks()
            pw = self.master.winfo_width()
            ph = self.master.winfo_height()
            px = self.master.winfo_rootx()
            py = self.master.winfo_rooty()

            w = self.winfo_width()
            h = self.winfo_height()

            x = px + max(0, (pw - w) // 2)
            y = py + max(0, (ph - h) // 2)

            self.geometry(f"+{x}+{y}")
            self.lift()
            self.focus_force()
        except Exception:
            pass

    def _set_window_icon(self) -> None:
        """Attempt to set the window icon from assets/logo.ico or logo.png."""
        ico_path = _ASSETS_DIR / "logo.ico"
        png_path = _ASSETS_DIR / "logo.png"

        try:
            if ico_path.exists():
                self.iconbitmap(str(ico_path))
            elif png_path.exists():
                from PIL import ImageTk
                img = Image.open(png_path).resize((64, 64), Image.LANCZOS)
                self._icon_photo = ImageTk.PhotoImage(img)
                self.iconphoto(True, self._icon_photo)
        except Exception as exc:
            logger.debug("Could not set ImagePreview window icon: %s", exc)


# ---------------------------------------------------------------------------
# Main Word Replacer Dialog
# ---------------------------------------------------------------------------


class WordReplacerDialog(ctk.CTkToplevel):
    """Interactive non-modal desktop window for line-wise Word document image replacement."""

    DESKTOP_BREAKPOINT = 960

    def __init__(
        self,
        parent: ctk.CTk,
        initial_folder: Optional[str] = None,
        initial_docx: Optional[str] = None,
        on_docx_used: Optional[callable] = None,
        on_close: Optional[callable] = None,
    ) -> None:
        super().__init__(parent)
        self.parent_app = parent
        self._on_docx_used = on_docx_used
        self._on_close = on_close
        self._is_processing = False
        self._current_layout_mode: Optional[str] = None
        self._resize_timer: Optional[str] = None

        self.title("Word Image Replacer — Screenshot Organizer")
        self.geometry("860x820")
        self.minsize(720, 600)
        self.resizable(True, True)
        self._setup_window_properties()

        # State
        self._docx_path: Optional[Path] = Path(initial_docx) if initial_docx else None
        self._folder_path: Optional[Path] = (
            Path(initial_folder) if initial_folder else None
        )
        self._doc_image_count: int = 0
        self._image_paths: list[Path] = []
        self._excluded_paths: list[Path] = []
        # Cache holds: path_str -> (CTkImage, (orig_w, orig_h))
        self._thumbnail_cache: dict[str, Tuple[ctk.CTkImage, Tuple[int, int]]] = {}

        # Drag state
        self._drag_start_idx: Optional[int] = None
        self._row_frames: list[ctk.CTkFrame] = []

        self._build_ui()
        self.after(60, self._center_and_lift)

        # Keyboard shortcuts
        self.bind("<Prior>", lambda e: self._scroll_page(-1))
        self.bind("<Next>", lambda e: self._scroll_page(1))
        self.bind("<Escape>", lambda e: self._on_close_dialog())
        self.bind("<Configure>", self._on_configure)

        self.protocol("WM_DELETE_WINDOW", self._on_close_dialog)

        # Initial load if paths were supplied
        if self._docx_path and self._docx_path.exists():
            self._docx_entry.insert(0, str(self._docx_path))
            self._rescan_docx()

        if self._folder_path and self._folder_path.exists():
            self._folder_entry.insert(0, str(self._folder_path))
            self._load_folder_images()

    # ------------------------------------------------------------------
    # Window Properties & Desktop Management
    # ------------------------------------------------------------------

    def _setup_window_properties(self) -> None:
        """Configure Windows top-level styles for full taskbar, minimize, and maximize support."""
        self._set_window_icon()

        if sys.platform.startswith("win"):
            self.after(80, self._apply_win32_styles)

    def _apply_win32_styles(self) -> None:
        """Detach owner and add WS_EX_APPWINDOW so Windows treats this as a first-class desktop window."""
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = int(self.wm_frame(), 16)
            if hwnd == 0:
                return

            GWLP_HWNDPARENT = -8
            GWL_EXSTYLE = -20
            GWL_STYLE = -16
            WS_EX_APPWINDOW = 0x00040000
            WS_MINIMIZEBOX = 0x00020000
            WS_MAXIMIZEBOX = 0x00010000

            # Detach owner so window has its own taskbar button and minimizes cleanly
            user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, 0)

            # Ensure minimize and maximize box styles are active
            style = user32.GetWindowLongW(hwnd, GWL_STYLE)
            user32.SetWindowLongW(hwnd, GWL_STYLE, style | WS_MINIMIZEBOX | WS_MAXIMIZEBOX)

            # Ensure WS_EX_APPWINDOW is enabled
            exstyle = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, exstyle | WS_EX_APPWINDOW)

            SWP_FRAMECHANGED = 0x0020
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            SWP_NOZORDER = 0x0004
            user32.SetWindowPos(
                hwnd, 0, 0, 0, 0, 0,
                SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER,
            )
        except Exception as exc:
            logger.debug("Could not apply Win32 window styles: %s", exc)

    def _set_window_icon(self) -> None:
        """Attempt to set the window icon from assets/logo.ico or logo.png."""
        ico_path = _ASSETS_DIR / "logo.ico"
        png_path = _ASSETS_DIR / "logo.png"

        try:
            if ico_path.exists():
                self.iconbitmap(str(ico_path))
            elif png_path.exists():
                from PIL import ImageTk
                img = Image.open(png_path).resize((64, 64), Image.LANCZOS)
                self._icon_photo = ImageTk.PhotoImage(img)
                self.iconphoto(True, self._icon_photo)
        except Exception as exc:
            logger.debug("Could not set WordReplacer window icon: %s", exc)

    def _on_close_dialog(self) -> None:
        """Handle window close event."""
        if getattr(self, "_is_processing", False):
            return
        if self._on_close:
            try:
                self._on_close()
            except Exception:
                pass
        self.destroy()

    # ------------------------------------------------------------------
    # UI Setup & Responsive Desktop Layout
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()

        self._body = ctk.CTkFrame(self, fg_color="transparent")
        self._body.grid(row=1, column=0, sticky="nsew", padx=16, pady=(10, 14))

        self._build_selectors_card(self._body)
        self._build_options_and_actions(self._body)
        self._build_sequence_card(self._body)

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

        # Constrain max width and center on ultra-wide desktop monitors
        if target_mode == "desktop":
            max_w = 1480
            side_pad = max(16, (width - max_w) // 2)
            self._body.grid_configure(padx=side_pad)
        else:
            self._body.grid_configure(padx=16)

        if target_mode != self._current_layout_mode:
            self._apply_layout(target_mode)

    def _apply_layout(self, mode: str) -> None:
        """Arrange cards in a 2-column desktop dashboard or 1-column compact stack."""
        self._current_layout_mode = mode

        self._selectors_card.grid_forget()
        self._options_actions_card.grid_forget()
        self._sequence_card.grid_forget()

        if mode == "desktop":
            # ── 2-Column Desktop View ──────────────────────────────────
            # Left Column: Source Selection + Stats + Replacement Settings + Actions
            # Right Column: Picture Sequence fills full height
            self._body.grid_columnconfigure(0, weight=0, minsize=380)
            self._body.grid_columnconfigure(1, weight=1)
            self._body.grid_rowconfigure(0, weight=0)
            self._body.grid_rowconfigure(1, weight=1)
            self._body.grid_rowconfigure(2, weight=0)

            self._selectors_card.grid(
                row=0, column=0, padx=(0, 10), pady=(0, 10), sticky="new"
            )
            self._options_actions_card.grid(
                row=1, column=0, padx=(0, 10), pady=0, sticky="new"
            )
            self._sequence_card.grid(
                row=0, column=1, rowspan=2, padx=(10, 0), pady=0, sticky="nsew"
            )
        else:
            # ── 1-Column Compact Stack ────────────────────────────────
            self._body.grid_columnconfigure(0, weight=1)
            self._body.grid_columnconfigure(1, weight=0, minsize=0)
            self._body.grid_rowconfigure(0, weight=0)
            self._body.grid_rowconfigure(1, weight=1)
            self._body.grid_rowconfigure(2, weight=0)

            self._selectors_card.grid(
                row=0, column=0, padx=0, pady=(0, 10), sticky="ew"
            )
            self._sequence_card.grid(
                row=1, column=0, padx=0, pady=(0, 10), sticky="nsew"
            )
            self._options_actions_card.grid(
                row=2, column=0, padx=0, pady=0, sticky="ew"
            )

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, corner_radius=0, height=64, fg_color=("white", "#0f172a"))
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)
        header.grid_propagate(False)

        ctk.CTkLabel(header, text="📄", font=ctk.CTkFont(size=28)).grid(
            row=0, column=0, padx=(20, 8), pady=12
        )

        title_frame = ctk.CTkFrame(header, fg_color="transparent")
        title_frame.grid(row=0, column=1, sticky="w", pady=10)

        ctk.CTkLabel(
            title_frame,
            text="Word Document Image Replacer",
            font=ctk.CTkFont(size=17, weight="bold"),
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_frame,
            text="Replace images in your Word file line-wise with your screenshot sequence",
            font=ctk.CTkFont(size=11),
            text_color=("gray50", "gray70"),
        ).pack(anchor="w")

    def _build_selectors_card(self, parent: ctk.CTkFrame) -> None:
        card = ctk.CTkFrame(parent, corner_radius=12)
        card.grid_columnconfigure(1, weight=1)
        self._selectors_card = card

        ctk.CTkLabel(
            card,
            text="SOURCE SELECTION",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=_CAPS_LABEL,
        ).grid(row=0, column=0, columnspan=3, padx=16, pady=(14, 4), sticky="w")

        # 1. Word Document
        ctk.CTkLabel(card, text="Word File (.docx)", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=1, column=0, padx=(16, 10), pady=6, sticky="w"
        )
        self._docx_entry = ctk.CTkEntry(
            card, placeholder_text="Select target .docx file...", height=34, corner_radius=8
        )
        self._docx_entry.grid(row=1, column=1, padx=(0, 8), pady=6, sticky="ew")
        ctk.CTkButton(
            card, text="Browse", width=76, height=34, corner_radius=8, command=self._browse_docx
        ).grid(row=1, column=2, padx=(0, 16), pady=6)

        # 2. Image Folder
        ctk.CTkLabel(card, text="Pictures Folder", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=2, column=0, padx=(16, 10), pady=6, sticky="w"
        )
        self._folder_entry = ctk.CTkEntry(
            card, placeholder_text="Select folder with screenshots...", height=34, corner_radius=8
        )
        self._folder_entry.grid(row=2, column=1, padx=(0, 8), pady=6, sticky="ew")
        ctk.CTkButton(
            card, text="Browse", width=76, height=34, corner_radius=8, command=self._browse_folder
        ).grid(row=2, column=2, padx=(0, 16), pady=6)

        # Stats banner integrated directly into selectors card
        self._stats_frame = ctk.CTkFrame(card, corner_radius=8, fg_color=("gray90", "gray18"))
        self._stats_frame.grid(row=3, column=0, columnspan=3, padx=16, pady=(8, 14), sticky="ew")
        self._stats_frame.grid_columnconfigure(0, weight=1)

        self._stats_label = ctk.CTkLabel(
            self._stats_frame,
            text="Select a Word document and a pictures folder to begin.",
            font=ctk.CTkFont(size=12),
            wraplength=340,
            justify="left",
        )
        self._stats_label.pack(padx=12, pady=6, anchor="w", fill="x")

    def _build_sequence_card(self, parent: ctk.CTkFrame) -> None:
        """Card containing detection statistics and reorderable picture list."""
        card = ctk.CTkFrame(parent, corner_radius=12)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)
        self._sequence_card = card

        # Header bar inside card
        header_bar = ctk.CTkFrame(card, fg_color="transparent")
        header_bar.grid(row=0, column=0, padx=16, pady=(12, 6), sticky="ew")
        header_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header_bar,
            text="PICTURE SEQUENCE (DRAG ⠿ OR USE ▲ / ▼ TO REORDER • CLICK IMAGE TO ENLARGE)",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=_CAPS_LABEL,
        ).grid(row=0, column=0, sticky="w")

        btn_tools = ctk.CTkFrame(header_bar, fg_color="transparent")
        btn_tools.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            btn_tools,
            text="↺ Natural Order",
            width=96,
            height=26,
            corner_radius=6,
            font=ctk.CTkFont(size=11),
            fg_color=("gray85", "gray25"),
            text_color=("gray20", "gray90"),
            command=self._reset_to_natural_order,
        ).pack(side="left", padx=(0, 6))

        self._restore_btn = ctk.CTkButton(
            btn_tools,
            text="Restore Excluded (0)",
            width=118,
            height=26,
            corner_radius=6,
            font=ctk.CTkFont(size=11),
            state="disabled",
            fg_color=("gray85", "gray25"),
            text_color=("gray20", "gray90"),
            command=self._restore_all_excluded,
        )
        self._restore_btn.pack(side="left")

        # Scrollable picture list
        self._scroll_frame = ctk.CTkScrollableFrame(
            card, corner_radius=8, fg_color="transparent"
        )
        self._scroll_frame.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="nsew")
        self._scroll_frame.grid_columnconfigure(0, weight=1)

        # Boost scroll sensitivity from sluggish 20px/notch to responsive ~100px/notch
        try:
            self._scroll_frame._parent_canvas.configure(yscrollincrement=5)
        except Exception as exc:
            logger.debug("Could not configure yscrollincrement: %s", exc)

        # Empty state prompt
        self._empty_label = ctk.CTkLabel(
            self._scroll_frame,
            text="No pictures loaded yet.\nSelect a folder above to see and rearrange pictures.",
            font=ctk.CTkFont(size=13),
            text_color=("gray50", "gray60"),
        )
        self._empty_label.pack(pady=40)

    def _build_options_and_actions(self, parent: ctk.CTkFrame) -> None:
        card = ctk.CTkFrame(parent, corner_radius=12)
        card.grid_columnconfigure(0, weight=1)
        self._options_actions_card = card

        # Section Header
        ctk.CTkLabel(
            card,
            text="REPLACEMENT SETTINGS",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=_CAPS_LABEL,
        ).pack(anchor="w", padx=16, pady=(14, 6))

        # Preserve Aspect Ratio
        self._aspect_ratio_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            card,
            text="Preserve aspect ratio (no distortion)",
            variable=self._aspect_ratio_var,
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w", padx=16, pady=4)

        # File Mode Radio buttons
        self._mode_var = ctk.StringVar(value="new_file")
        mode_frame = ctk.CTkFrame(card, fg_color="transparent")
        mode_frame.pack(fill="x", padx=16, pady=(6, 12))

        ctk.CTkRadioButton(
            mode_frame,
            text="Save as new file ([name]_updated.docx)",
            variable=self._mode_var,
            value="new_file",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w", pady=(0, 4))

        ctk.CTkRadioButton(
            mode_frame,
            text="Overwrite original (auto .bak backup)",
            variable=self._mode_var,
            value="overwrite",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w")

        # Action Buttons Box
        act_box = ctk.CTkFrame(card, fg_color="transparent")
        act_box.pack(fill="x", padx=16, pady=(4, 14))
        act_box.grid_columnconfigure(0, weight=1)

        self._replace_btn = ctk.CTkButton(
            act_box,
            text="▶   Replace Images in Word",
            height=40,
            corner_radius=9,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#1d4ed8",
            hover_color="#1e40af",
            command=self._execute_replacement,
        )
        self._replace_btn.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        self._status_label = ctk.CTkLabel(
            act_box,
            text="Ready",
            font=ctk.CTkFont(size=12),
            text_color=("gray40", "gray65"),
        )
        self._status_label.grid(row=1, column=0, sticky="w")

        ctk.CTkButton(
            act_box,
            text="Cancel",
            width=76,
            height=32,
            corner_radius=7,
            fg_color=("gray80", "gray25"),
            text_color=("gray10", "gray90"),
            command=self._on_close_dialog,
        ).grid(row=1, column=1, sticky="e")

    # ------------------------------------------------------------------
    # Data Loading & Scanning
    # ------------------------------------------------------------------

    def _browse_docx(self) -> None:
        path = fd.askopenfilename(
            title="Select Word Document",
            filetypes=[("Word Documents (*.docx)", "*.docx"), ("All Files (*.*)", "*.*")],
            parent=self,
        )
        if path:
            self._docx_path = Path(path)
            self._docx_entry.delete(0, tk.END)
            self._docx_entry.insert(0, str(self._docx_path))
            self._rescan_docx()
            if self._on_docx_used:
                self._on_docx_used(str(self._docx_path))

    def _browse_folder(self) -> None:
        folder = fd.askdirectory(title="Select Folder With Pictures", parent=self)
        if folder:
            self._folder_path = Path(folder)
            self._folder_entry.delete(0, tk.END)
            self._folder_entry.insert(0, str(self._folder_path))
            self._load_folder_images()

    def _rescan_docx(self) -> None:
        if not self._docx_path or not self._docx_path.exists():
            self._doc_image_count = 0
        else:
            self._doc_image_count = WordReplacer.count_doc_images(self._docx_path)
        self._update_stats_banner()
        self._render_picture_list()

    def _load_folder_images(self) -> None:
        if not self._folder_path or not self._folder_path.is_dir():
            self._image_paths = []
        else:
            self._image_paths = get_folder_images(self._folder_path)
            self._excluded_paths = []

        self._update_stats_banner()
        self._render_picture_list()

    def _update_stats_banner(self) -> None:
        total_pics = len(self._image_paths)
        if not self._docx_path and not self._folder_path:
            self._stats_label.configure(
                text="Select a Word document and a pictures folder to begin."
            )
            return

        doc_info = f"Found {self._doc_image_count} image(s) in Word" if self._docx_path else "No Word file loaded"
        folder_info = f"{total_pics} picture(s) in folder" if self._folder_path else "No folder selected"

        # Check for missing step numbers in filenames
        missing_note = ""
        step_numbers = []
        for p in self._image_paths:
            import re
            m = re.findall(r"\d+", p.name)
            if m:
                step_numbers.append(int(m[-1]))

        if len(step_numbers) >= 2:
            expected_span = max(step_numbers) - min(step_numbers) + 1
            if expected_span > len(step_numbers):
                missing_note = " • Note: non-consecutive steps detected (deleted pictures handled seamlessly)"

        if self._doc_image_count > 0 and total_pics > 0:
            if total_pics < self._doc_image_count:
                match_info = f" • ⚠ First {total_pics} Word image(s) will be replaced"
            elif total_pics > self._doc_image_count:
                match_info = f" • First {self._doc_image_count} pictures match Word images"
            else:
                match_info = " • Exact match (1-to-1)"
        else:
            match_info = ""

        self._stats_label.configure(
            text=f"{doc_info}   |   {folder_info}{match_info}{missing_note}"
        )

    # ------------------------------------------------------------------
    # Interactive Reordering & Large Thumbnail UI
    # ------------------------------------------------------------------

    def _get_thumbnail(self, path: Path) -> Tuple[Optional[ctk.CTkImage], Tuple[int, int]]:
        """Load and cache a generous 140x80 thumbnail and full resolution."""
        key = str(path)
        if key in self._thumbnail_cache:
            return self._thumbnail_cache[key]

        try:
            with Image.open(path) as img:
                orig_size = img.size
                thumb = img.copy()
                thumb.thumbnail((140, 80), Image.Resampling.LANCZOS)
                ctk_img = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=thumb.size)
                self._thumbnail_cache[key] = (ctk_img, orig_size)
                return ctk_img, orig_size
        except Exception as exc:
            logger.debug("Failed to load thumbnail for %s: %s", path, exc)
            return None, (0, 0)

    def _render_picture_list(self) -> None:
        """Clear and re-render the scrollable picture list with large visible thumbnails."""
        for child in self._scroll_frame.winfo_children():
            child.destroy()

        self._row_frames.clear()

        if not self._image_paths:
            self._empty_label = ctk.CTkLabel(
                self._scroll_frame,
                text="No pictures loaded yet.\nSelect a folder above to see and rearrange pictures.",
                font=ctk.CTkFont(size=13),
                text_color=("gray50", "gray60"),
            )
            self._empty_label.pack(pady=40)
            return

        total_pics = len(self._image_paths)
        for idx, path in enumerate(self._image_paths):
            row_frame = ctk.CTkFrame(
                self._scroll_frame,
                corner_radius=10,
                fg_color=_ROW_BG,
                border_width=1,
                border_color=_ROW_BORDER,
            )
            row_frame.pack(fill="x", padx=4, pady=4)
            row_frame.grid_columnconfigure(3, weight=1)
            self._row_frames.append(row_frame)

            # Double-click anywhere on row opens system viewer
            row_frame.bind(
                "<Double-Button-1>",
                lambda e, p=path: self._open_system_file(p),
            )

            # 1. Drag Handle
            handle = ctk.CTkLabel(
                row_frame,
                text="⠿",
                font=ctk.CTkFont(size=20, weight="bold"),
                text_color=("gray45", "gray65"),
                cursor="fleur",
                width=28,
            )
            handle.grid(row=0, column=0, padx=(10, 4), pady=10)
            self._bind_drag_events(handle, idx)
            self._bind_drag_events(row_frame, idx)

            # 2. Badge (Slot Mapping)
            is_matched = idx < self._doc_image_count
            badge_text = f"Word #{idx + 1}" if is_matched else f"#{idx + 1} (Unused)"
            badge_bg = _BADGE_MATCH if is_matched else _BADGE_UNUSED
            badge_txt_color = _BADGE_MATCH_TXT if is_matched else _BADGE_UNUSED_TXT

            badge = ctk.CTkFrame(row_frame, corner_radius=6, fg_color=badge_bg)
            badge.grid(row=0, column=1, padx=(2, 10), pady=10)
            ctk.CTkLabel(
                badge,
                text=badge_text,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=badge_txt_color,
            ).pack(padx=8, pady=4)

            # 3. Large Thumbnail Box (140x80 container with click preview)
            thumb, (orig_w, orig_h) = self._get_thumbnail(path)

            thumb_card = ctk.CTkFrame(
                row_frame,
                width=144,
                height=84,
                corner_radius=7,
                fg_color=("gray90", "#090d16"),
                border_width=1,
                border_color=_ROW_BORDER,
                cursor="hand2",
            )
            thumb_card.grid(row=0, column=2, padx=(0, 14), pady=8)
            thumb_card.grid_propagate(False)

            if thumb:
                img_lbl = ctk.CTkLabel(thumb_card, image=thumb, text="", cursor="hand2")
                img_lbl.place(relx=0.5, rely=0.5, anchor="center")
                img_lbl.bind("<Button-1>", lambda e, i=idx: self._open_preview(i))
                img_lbl.bind("<Double-Button-1>", lambda e, p=path: self._open_system_file(p))
            else:
                ctk.CTkLabel(thumb_card, text="🖼", font=ctk.CTkFont(size=24)).place(
                    relx=0.5, rely=0.5, anchor="center"
                )

            thumb_card.bind("<Button-1>", lambda e, i=idx: self._open_preview(i))
            thumb_card.bind("<Double-Button-1>", lambda e, p=path: self._open_system_file(p))

            # 4. Filename & Dimensions Info
            info_frame = ctk.CTkFrame(row_frame, fg_color="transparent")
            info_frame.grid(row=0, column=3, sticky="w", pady=8)

            title_lbl = ctk.CTkLabel(
                info_frame,
                text=path.name,
                font=ctk.CTkFont(size=13, weight="bold"),
                cursor="hand2",
            )
            title_lbl.pack(anchor="w")
            title_lbl.bind("<Button-1>", lambda e, i=idx: self._open_preview(i))

            try:
                size_kb = path.stat().st_size / 1024
                if orig_w > 0 and orig_h > 0:
                    dim_text = f"{orig_w} × {orig_h} px  •  {size_kb:.1f} KB"
                else:
                    dim_text = f"{size_kb:.1f} KB"
            except OSError:
                dim_text = ""

            ctk.CTkLabel(
                info_frame,
                text=dim_text,
                font=ctk.CTkFont(size=11),
                text_color=("gray45", "gray65"),
            ).pack(anchor="w", pady=(1, 2))

            # Clickable hint badge
            hint_lbl = ctk.CTkLabel(
                info_frame,
                text="🔍 Click image to enlarge",
                font=ctk.CTkFont(size=10, weight="bold"),
                text_color=("#2563eb", "#60a5fa"),
                cursor="hand2",
            )
            hint_lbl.pack(anchor="w")
            hint_lbl.bind("<Button-1>", lambda e, i=idx: self._open_preview(i))

            # 5. Toolbar Actions: [🔍 View] [▲ Up] [▼ Down] [✕ Exclude]
            act_col = ctk.CTkFrame(row_frame, fg_color="transparent")
            act_col.grid(row=0, column=4, padx=(8, 14), pady=8)

            # View preview button
            btn_view = ctk.CTkButton(
                act_col,
                text="🔍 View",
                width=64,
                height=30,
                corner_radius=6,
                font=ctk.CTkFont(size=11),
                fg_color=("gray85", "gray25"),
                text_color=("gray15", "gray90"),
                command=lambda i=idx: self._open_preview(i),
            )
            btn_view.pack(side="left", padx=3)

            # Up button
            btn_up = ctk.CTkButton(
                act_col,
                text="▲",
                width=30,
                height=30,
                corner_radius=6,
                font=ctk.CTkFont(size=11),
                state="normal" if idx > 0 else "disabled",
                command=lambda i=idx: self._move_item(i, i - 1),
            )
            btn_up.pack(side="left", padx=2)

            # Down button
            btn_dn = ctk.CTkButton(
                act_col,
                text="▼",
                width=30,
                height=30,
                corner_radius=6,
                font=ctk.CTkFont(size=11),
                state="normal" if idx < total_pics - 1 else "disabled",
                command=lambda i=idx: self._move_item(i, i + 1),
            )
            btn_dn.pack(side="left", padx=2)

            # Exclude button
            btn_del = ctk.CTkButton(
                act_col,
                text="✕",
                width=30,
                height=30,
                corner_radius=6,
                font=ctk.CTkFont(size=11),
                fg_color=("#fee2e2", "#450a0a"),
                hover_color=("#fca5a5", "#7f1d1d"),
                text_color=("#991b1b", "#fca5a5"),
                command=lambda i=idx: self._exclude_item(i),
            )
            btn_del.pack(side="left", padx=(2, 0))

        # Update restore button state
        exc_count = len(self._excluded_paths)
        self._restore_btn.configure(
            text=f"Restore Excluded ({exc_count})",
            state="normal" if exc_count > 0 else "disabled",
        )

    # ------------------------------------------------------------------
    # Image Preview & External Open
    # ------------------------------------------------------------------

    def _open_preview(self, idx: int) -> None:
        """Open the interactive image preview modal."""
        if not self._image_paths or not (0 <= idx < len(self._image_paths)):
            return

        preview = ImagePreviewDialog(
            parent=self,
            image_paths=self._image_paths,
            initial_index=idx,
            doc_image_count=self._doc_image_count,
        )
        preview.lift()
        preview.focus_force()

    def _open_system_file(self, path: Path) -> None:
        """Open the image file directly in the system image viewer (e.g. Photos)."""
        try:
            os.startfile(str(path))
        except OSError as exc:
            logger.warning("Could not open file in system viewer: %s", exc)

    def _scroll_page(self, direction: int) -> None:
        """Scroll by page using keyboard PageUp / PageDown."""
        try:
            self._scroll_frame._parent_canvas.yview("scroll", direction * 40, "units")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Drag-and-Drop Implementation
    # ------------------------------------------------------------------

    def _bind_drag_events(self, widget: tk.Widget, idx: int) -> None:
        widget.bind("<ButtonPress-1>", lambda e, i=idx: self._on_drag_start(e, i))
        widget.bind("<B1-Motion>", self._on_drag_motion)
        widget.bind("<ButtonRelease-1>", self._on_drag_release)

    def _on_drag_start(self, event: tk.Event, idx: int) -> None:
        self._drag_start_idx = idx
        if 0 <= idx < len(self._row_frames):
            self._row_frames[idx].configure(fg_color=_ROW_DRAG_BG)

    def _on_drag_motion(self, event: tk.Event) -> None:
        if self._drag_start_idx is None:
            return

        y_root = event.y_root
        target_idx: Optional[int] = None

        for i, row in enumerate(self._row_frames):
            try:
                row_y = row.winfo_rooty()
                row_h = row.winfo_height()
                if row_y <= y_root <= row_y + row_h:
                    target_idx = i
                    break
            except Exception:
                pass

        if target_idx is not None and target_idx != self._drag_start_idx:
            # Perform immediate swap and continue drag
            item = self._image_paths.pop(self._drag_start_idx)
            self._image_paths.insert(target_idx, item)
            self._drag_start_idx = target_idx
            self._render_picture_list()
            # Highlight current dragged row
            if 0 <= self._drag_start_idx < len(self._row_frames):
                self._row_frames[self._drag_start_idx].configure(fg_color=_ROW_DRAG_BG)

    def _on_drag_release(self, event: tk.Event) -> None:
        self._drag_start_idx = None
        self._render_picture_list()

    # ------------------------------------------------------------------
    # List Manipulation Actions
    # ------------------------------------------------------------------

    def _move_item(self, from_idx: int, to_idx: int) -> None:
        if 0 <= from_idx < len(self._image_paths) and 0 <= to_idx < len(self._image_paths):
            item = self._image_paths.pop(from_idx)
            self._image_paths.insert(to_idx, item)
            self._render_picture_list()

    def _exclude_item(self, idx: int) -> None:
        if 0 <= idx < len(self._image_paths):
            excluded = self._image_paths.pop(idx)
            self._excluded_paths.append(excluded)
            self._update_stats_banner()
            self._render_picture_list()

    def _restore_all_excluded(self) -> None:
        if self._excluded_paths:
            self._image_paths.extend(self._excluded_paths)
            self._excluded_paths.clear()
            self._image_paths.sort(key=natural_sort_key)
            self._update_stats_banner()
            self._render_picture_list()

    def _reset_to_natural_order(self) -> None:
        """Reset the active pictures to default natural alphanumeric sequence."""
        if self._image_paths:
            self._image_paths.sort(key=natural_sort_key)
            self._render_picture_list()

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    def _execute_replacement(self) -> None:
        if not self._docx_path or not self._docx_path.exists():
            messagebox.showwarning(
                "Missing Word File",
                "Please select an existing Word (.docx) document first.",
                parent=self,
            )
            return

        if not self._image_paths:
            messagebox.showwarning(
                "No Pictures Available",
                "Please select a folder containing images to replace into the document.",
                parent=self,
            )
            return

        if self._doc_image_count == 0:
            messagebox.showinfo(
                "No Images In Document",
                "The selected Word document does not contain any image placeholders.",
                parent=self,
            )
            return

        self._replace_btn.configure(state="disabled")
        self._status_label.configure(text="Processing Word document...")
        self.update_idletasks()
        self._is_processing = True

        overwrite = self._mode_var.get() == "overwrite"
        preserve_aspect = self._aspect_ratio_var.get()

        try:
            result = WordReplacer.replace_images(
                docx_path=self._docx_path,
                image_paths=self._image_paths,
                preserve_aspect_ratio=preserve_aspect,
                overwrite_with_backup=overwrite,
            )
        except Exception as exc:
            logger.error("Error during replacement: %s", exc)
            messagebox.showerror(
                "Replacement Failed",
                f"An error occurred while replacing images:\n{exc}",
                parent=self,
            )
            self._replace_btn.configure(state="normal")
            self._status_label.configure(text="Failed")
            return
        finally:
            self._is_processing = False

        self._replace_btn.configure(state="normal")
        self._status_label.configure(text="Finished")

        if not result.success:
            messagebox.showerror(
                "Replacement Incomplete",
                result.message,
                parent=self,
            )
            return

        # Show success dialog with quick actions
        self._show_completion_dialog(result)

    def _show_completion_dialog(self, result) -> None:
        out_path = result.output_path
        summary = (
            f"🎉 Success!\n\n"
            f"• Images Replaced: {result.replaced_count} of {result.total_doc_images}\n"
            f"• Output File: {out_path.name if out_path else ''}\n\n"
            f"Would you like to open the modified Word document now?"
        )

        resp = messagebox.askyesno(
            "Replacement Complete",
            summary,
            parent=self,
        )

        if resp and out_path and out_path.exists():
            try:
                os.startfile(str(out_path))
            except OSError as exc:
                logger.warning("Could not open file: %s", exc)

    def _center_and_lift(self) -> None:
        """Center the dialog over the parent window and focus it."""
        try:
            self.update_idletasks()
            pw = self.parent_app.winfo_width()
            ph = self.parent_app.winfo_height()
            px = self.parent_app.winfo_rootx()
            py = self.parent_app.winfo_rooty()

            w = self.winfo_width()
            h = self.winfo_height()

            x = px + max(0, (pw - w) // 2)
            y = py + max(0, (ph - h) // 2)

            self.geometry(f"+{x}+{y}")
            if self.state() != "iconic":
                self.lift()
                self.focus_force()
        except Exception as exc:
            logger.debug("Failed centering WordReplacer dialog: %s", exc)
