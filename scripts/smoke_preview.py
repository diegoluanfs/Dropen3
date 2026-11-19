"""Opt-in GUI smoke check of the actual Tk preview and optional HighGUI window.

Run from the project root: python scripts/smoke_preview.py --highgui
This does not instantiate the full CustomTkinter application or validate science.
"""
import argparse
import importlib.util
from pathlib import Path
import sys
import types

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if importlib.util.find_spec('customtkinter') is None:
    # Only the preview mixin is exercised; compat.py imports theme functions.
    stub = types.ModuleType('customtkinter')
    stub.set_appearance_mode = lambda *_: None
    stub.set_default_color_theme = lambda *_: None
    sys.modules['customtkinter'] = stub
    print('CustomTkinter missing: using import-only stub for isolated Tk preview.')

import tkinter as tk
import numpy as np
import cv2
from dropen3.ui.viewport import ViewportMixin
from dropen3.ui.frame_picker import FramePicker


class PreviewWindow(ViewportMixin, tk.Tk):
    def __init__(self):
        super().__init__()
        self.geometry('840x660')
        self.zoom_factor = 1.0
        self.roi_zoom = None
        self.img_result_original = None
        self.zoom_hover_enabled = False
        self.zoom_label = None
        self.dragging = False
        self.pan_x_var = tk.DoubleVar(value=0.5)
        self.pan_y_var = tk.DoubleVar(value=0.5)
        self.lbl_status = tk.Label(self, text='Smoke test controls')
        self.lbl_status.pack(side='bottom')
        holder = tk.Frame(self)
        holder.pack(fill='both', expand=True)
        holder.pack_propagate(False)
        self.canvas_view = tk.Label(holder, bd=0, padx=0, pady=0, highlightthickness=0)
        self.canvas_view.pack(fill='both', expand=True)
        self.canvas_view.bind('<Configure>', self._on_view_configure)


def run(highgui):
    win = PreviewWindow()
    try:
        win.update()
        frame = np.zeros((3840, 2160, 3), np.uint8)
        frame[::2, ::2] = (0, 0, 255)
        frame[1::2, 1::2] = (255, 0, 0)
        win.display_frame(frame)
        win.update()
        fit = win._view_transform
        assert fit.source == (0, 0, 2160, 3840)
        assert win.winfo_width() == 840 and win.winfo_height() == 660
        assert win.lbl_status.winfo_ismapped()
        for _ in range(40):
            win.apply_zoom(1.2)
        win.update()
        previous = win._view_transform
        win.apply_zoom(1 / 1.2)
        assert win._view_transform.source != previous.source
        win.reset_zoom()
        assert win._view_transform.source == fit.source
        win.geometry('720x520')
        win.update()
        assert win.winfo_width() == 720 and win.winfo_height() == 520
        assert win.lbl_status.winfo_ismapped()
        assert win._view_transform.display[3] <= win.canvas_view.winfo_height()
        np.testing.assert_array_equal(win.img_result_original, frame)
        print('TK PREVIEW PASS: portrait 2160x3840, resize, fit, zoom max/out, intact input and controls.')
        if highgui:
            picker = FramePicker(win, 'Dropen3 smoke: bounded HighGUI preview')
            try:
                picker.show(frame)
                cv2.waitKeyEx(50)
                assert cv2.getWindowProperty(picker.name, cv2.WND_PROP_VISIBLE) >= 1
                assert picker.transform.source == (0, 0, 2160, 3840)
                picker.zoom = 32
                picker.show(frame)
                assert picker.transform.source != (0, 0, 2160, 3840)
                print('HIGHGUI PREVIEW PASS: actual display window, bounded portrait frame and pixel zoom.')
            finally:
                picker.close()
    finally:
        win.destroy()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--highgui', action='store_true')
    run(parser.parse_args().highgui)
