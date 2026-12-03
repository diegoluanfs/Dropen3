"""Regression tests for child-window icon callbacks."""

import sys
import tkinter as tk

import customtkinter as ctk
import pytest

from dropen3.ui.branding import configure_child_window


@pytest.mark.skipif(
    sys.platform != "win32",
    reason="Windows-specific icon initialization"
)
def test_icon_callback_lifecycle():
    root = ctk.CTk()
    root.withdraw()

    try:
        window = ctk.CTkToplevel(root)
        configure_child_window(window)

        first = window._dropen3_icon_after_id

        assert first is not None
        assert first in root.tk.call("after", "info")

        # Reconfiguration must cancel the old callback.
        configure_child_window(window)

        second = window._dropen3_icon_after_id

        assert second is not None
        assert second != first
        assert first not in root.tk.call("after", "info")

        # Destroying a child widget must not cancel
        # the parent window's icon callback.
        child = tk.Label(window, text="Test")
        child.destroy()

        assert second in root.tk.call("after", "info")

        # Closing the window must cancel its callback.
        window.destroy()

        assert window._dropen3_icon_after_id is None
        assert second not in root.tk.call("after", "info")

    finally:
        root.destroy()
