"""Exercise the inline Analyze resize controller with real CustomTkinter widgets."""
import tkinter as tk

import pytest

from dropen3.ui.analyze_dropdown_resize import clamp_geometry, responsive_analyze_geometry


def test_clamp_geometry_with_narrow_parent():
    x, y, w, h = clamp_geometry(500, 300, 700, 600, 350, 310)
    assert 0 <= x and x + w <= 350
    assert 0 <= y and y + h <= 310
    assert w == 338 and h == 298


def test_real_dropdown_expands_wraps_and_resizes():
    ctk = pytest.importorskip('customtkinter')
    try:
        root = ctk.CTk()
    except tk.TclError as exc:
        pytest.skip(f'Tk display unavailable: {exc}')
    try:
        root.geometry('1000x680')
        parent = ctk.CTkFrame(root)
        parent.pack(fill='both', expand=True)
        panel = ctk.CTkFrame(parent, width=250, height=260)
        body = ctk.CTkScrollableFrame(panel, width=200, height=150)
        body.pack(padx=8, pady=8)
        group = ctk.CTkFrame(body)
        group.pack(padx=4, pady=4)
        text = 'Maximum diameter per droplet during the complete secondary droplet tracking analysis'
        button = ctk.CTkButton(group, text=text, width=180, height=30)
        button.pack(padx=6, pady=4)

        class Host:
            view_container = parent
            def _position_analyze_dropdown(self):
                x, y, w, h = responsive_analyze_geometry(self, panel, 12, 12, 250, 260)
                panel.configure(width=w, height=h)
                panel.place(x=x, y=y)

        host = Host()
        root.update()
        host._position_analyze_dropdown()
        root.update()
        initial = panel.winfo_width()
        assert initial > 250
        assert button.winfo_width() > 180
        assert button._text_label.cget('text') == text
        grip = panel._dropen3_resize_grip
        assert grip.winfo_ismapped()
        grip.event_generate('<ButtonPress-1>', x=5, y=5, rootx=500, rooty=400)
        grip.event_generate('<B1-Motion>', x=5, y=5, rootx=500-180, rooty=400+60)
        grip.event_generate('<ButtonRelease-1>', x=5, y=5)
        root.update()
        assert panel.winfo_width() < initial
        assert panel._dropen3_manual_size is not None
        label = button._text_label
        assert label.winfo_pixels(str(label.cget('wraplength'))) > 0
        assert label.winfo_reqheight() <= label.winfo_height()
        assert label.winfo_reqwidth() <= button.winfo_width()
        assert label.cget('text') == text
    finally:
        root.destroy()
