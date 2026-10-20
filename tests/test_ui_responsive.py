"""Unit tests for Responsive Desktop UI and Window Management."""

from pathlib import Path
import pytest
import customtkinter as ctk

from app import ScreenshotOrganizerApp
from gui.word_replacer import WordReplacerDialog


@pytest.fixture(scope="module")
def app():
    """Create a single ScreenshotOrganizerApp instance for the test module."""
    application = ScreenshotOrganizerApp()
    application.update()
    yield application
    try:
        if hasattr(application, "_word_replacer_dialog") and application._word_replacer_dialog:
            if application._word_replacer_dialog.winfo_exists():
                application._word_replacer_dialog.destroy()
        if application.winfo_exists():
            application.destroy()
    except Exception:
        pass


def test_home_frame_responsive_layout(app):
    """Verify HomeFrame dynamically switches between 2-column desktop and 1-column compact layouts."""
    home = app.home
    assert home is not None

    # Apply desktop mode (width >= 860)
    home._handle_resize(1200)
    app.update()
    assert home._current_layout_mode == "desktop"

    # In desktop mode, config card is in col 0 (rowspan=2), stats & buttons in col 1
    config_info = home._config_card.grid_info()
    stats_info = home._stats_card.grid_info()
    buttons_info = home._buttons_card.grid_info()

    assert config_info["column"] == 0
    assert config_info["rowspan"] == 2
    assert stats_info["column"] == 1
    assert buttons_info["column"] == 1

    # Switch to compact mode (width < 860)
    home._handle_resize(680)
    app.update()
    assert home._current_layout_mode == "compact"

    config_info = home._config_card.grid_info()
    stats_info = home._stats_card.grid_info()
    buttons_info = home._buttons_card.grid_info()

    assert config_info["column"] == 0
    assert config_info["row"] == 0
    assert stats_info["column"] == 0
    assert stats_info["row"] == 1
    assert buttons_info["column"] == 0
    assert buttons_info["row"] == 2


def test_word_replacer_dialog_desktop_responsive_modes(app):
    """Verify WordReplacerDialog responsive layout switching."""
    closed = False

    def on_close():
        nonlocal closed
        closed = True

    dialog = WordReplacerDialog(parent=app, on_close=on_close)
    dialog.update()

    # Verify window is resizable (minimize/maximize capable)
    assert dialog.resizable() == (True, True)

    # Test Desktop Wide Mode (width >= 960)
    dialog._apply_layout("desktop")
    dialog.update()
    assert dialog._current_layout_mode == "desktop"

    sel_info = dialog._selectors_card.grid_info()
    opt_info = dialog._options_actions_card.grid_info()
    seq_info = dialog._sequence_card.grid_info()

    # Left column (col 0): Selectors + Options/Actions; Right column (col 1): Sequence
    assert sel_info["column"] == 0
    assert opt_info["column"] == 0
    assert seq_info["column"] == 1
    assert seq_info["rowspan"] == 2

    # Test Compact Mode (width < 960)
    dialog._apply_layout("compact")
    dialog.update()
    assert dialog._current_layout_mode == "compact"

    sel_info = dialog._selectors_card.grid_info()
    opt_info = dialog._options_actions_card.grid_info()
    seq_info = dialog._sequence_card.grid_info()

    assert sel_info["column"] == 0
    assert sel_info["row"] == 0
    assert seq_info["column"] == 0
    assert seq_info["row"] == 1
    assert opt_info["column"] == 0
    assert opt_info["row"] == 2

    # Test closing
    dialog._on_close_dialog()
    assert closed is True


def test_word_replacer_single_instance_and_focus(app):
    """Verify clicking Word Replacer repeatedly does not create duplicate windows, tracks lifecycle,
    and never pre-populates previous pictures folder path."""
    # Set destination and session in app to ensure it doesn't leak into replacer
    app.home.set_dest_folder("C:/dummy_dest")
    app.home.session_name_entry.delete(0, "end")
    app.home.session_name_entry.insert(0, "DummySession")

    assert app._word_replacer_dialog is None

    app.open_word_replacer_action()
    app.update()

    dialog1 = app._word_replacer_dialog
    assert dialog1 is not None
    assert dialog1.winfo_exists()

    # Pictures folder entry must be blank on open (not remembered or pre-filled)
    assert dialog1._folder_entry.get() == ""
    assert dialog1._folder_path is None

    # Open again — should reuse the existing dialog
    app.open_word_replacer_action()
    app.update()
    assert app._word_replacer_dialog is dialog1

    # Close dialog — reference is cleaned up
    dialog1._on_close_dialog()
    app.update()
    assert app._word_replacer_dialog is None
