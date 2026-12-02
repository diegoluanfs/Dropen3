"""Regression: a live binary diagnostic must never pump OpenCV native GUI."""
from __future__ import annotations

from types import SimpleNamespace
from pathlib import Path
import tkinter as tk

import cv2
import numpy as np

from dropen3.ui import binary_viewer as previews


def test_binary_dispatch_never_creates_highgui_windows(monkeypatch):
    opened = []

    class SafeViewer:
        def __init__(self, owner, name, first):
            self.closed = False
            self.images = []
            self.owner = owner
            self.name = name
            opened.append(self)

        def is_open(self):
            return not self.closed

        def show(self, frame):
            self.images.append(frame.copy())

        def close(self):
            self.closed = True
            self.owner._binary_viewers.pop(self.name, None)

    from dropen3.ui import tk_binary_viewer
    monkeypatch.setattr(tk_binary_viewer, 'TkBinaryViewer', SafeViewer)
    for forbidden in ('namedWindow','imshow','waitKey','waitKeyEx','pollKey','getWindowProperty'):
        monkeypatch.setattr(cv2, forbidden, lambda *args, _name=forbidden, **kwargs: (_ for _ in ()).throw(AssertionError(_name)))

    owner = SimpleNamespace()
    first = np.arange(256, dtype=np.uint8).reshape(16, 16)
    pristine = first.copy()
    previews.show_binary_preview(owner, 'Binary Video Impact WLS', first)
    assert len(opened) == 1 and previews.is_binary_preview_open(owner, 'Binary Video Impact WLS')
    previews.show_binary_preview(owner, 'Binary Video Impact WLS', first)
    assert len(opened) == 1 and len(opened[0].images) == 2
    np.testing.assert_array_equal(pristine, first)
    previews.close_binary_preview(owner, 'Binary Video Impact WLS')
    previews.close_binary_preview(owner, 'Binary Video Impact WLS')
    assert not previews.is_binary_preview_open(owner, 'Binary Video Impact WLS')
    previews.show_binary_preview(owner, 'Binary Video Impact WLS', first)
    assert len(opened) == 2
    previews.close_all_binary_previews(owner)
    assert not owner._binary_viewers


def test_live_workflows_do_not_call_highgui_pump_or_window_manipulation():
    root = Path(__file__).resolve().parents[1]/'dropen3/workflows'
    for filename in ('impact.py', 'hysteresis.py'):
        source = (root/filename).read_text(encoding='utf8')
        for name in ('cv2.waitKey(', 'cv2.waitKeyEx(', 'cv2.pollKey(',
                     'cv2.getWindowProperty(', 'cv2.namedWindow(', 'cv2.destroyWindow('):
            assert name not in source, (filename, name)
        assert 'close_binary_preview(' in source
        assert 'show_binary_preview(' in source


def test_tk_binary_viewer_survives_move_resize_and_history(tmp_path):
    """Runs with an X display (xvfb-run on CI, native desktop on Windows)."""
    try:
        root = tk.Tk()
    except tk.TclError:
        import pytest
        pytest.skip('No graphical display')
    root.geometry('550x380+30+30')
    root.update()
    root.sidebar = None
    name = 'Binary Video Impact WLS'
    original = np.zeros((80, 120), dtype=np.uint8)
    original[30:70, 45:80] = 255
    pristine = original.copy()
    old_wait = cv2.waitKeyEx
    # If the new Tk preview accidentally pumps HighGUI, fail deterministically.
    cv2.waitKeyEx = lambda *_: (_ for _ in ()).throw(AssertionError('HighGUI pump used in Tk live preview'))
    try:
        previews.show_binary_preview(root, name, original)
        view = root._binary_viewers[name]
        root.update()
        # Always-visible toolbar at the top, with no instructional banner.
        assert view.toolbar.winfo_manager() == 'grid'
        assert not hasattr(view, 'guide')
        for i in range(30):
            frame = original.copy()
            frame[0, 0] = i
            previews.show_binary_preview(root, name, frame)
            if i % 4 == 0:
                view.window.geometry(f'{530+i*3}x{360+i*2}+{40+i}+{50+i}')
            root.update()
        view.window.after(50, lambda: None)
        root.update()
        assert view.is_open() and len(view.history) == 31
        assert not hasattr(view, 'guide')
        assert view.toolbar.winfo_manager() == 'grid'
        view.window.geometry('380x320+80+80')
        root.update()
        assert not hasattr(view, 'guide')
        assert view.toolbar.winfo_manager() == 'grid'
        view.step(-2)
        root.update()
        assert not view.follow_latest
        frozen_index = view.index
        previews.show_binary_preview(root, name, original.copy())
        root.update()
        assert view.index == frozen_index
        view.go_live()
        assert view.follow_latest
        view.change_zoom(1.5)
        view._render()
        assert view.transform is not None and view.zoom > 1
        np.testing.assert_array_equal(original, pristine)
        previews.close_all_binary_previews(root)
        assert not root._binary_viewers
        assert not view.is_open()
    finally:
        cv2.waitKeyEx = old_wait
        root.destroy()
