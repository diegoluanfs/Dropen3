"""Binary diagnostics reuse the *visible* Config WLS: Frame toolbar and slider.

The paint path is shared. Live previews still use Tk instead of native
OpenCV message processing, which previously triggered a fatal GIL error.
"""
from types import SimpleNamespace
import tkinter as tk

import cv2
import numpy as np
import pytest
from PIL import ImageTk

from dropen3.ui.frame_picker import FramePicker
from dropen3.ui.selection_toolbar import draw_toolbar, toolbar_layout, draw_frame_slider
from dropen3.ui.tk_binary_viewer import TkBinaryViewer, BINARY_MENU


def _root():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip('Graphical display unavailable')
    root.geometry('850x610+50+50')
    root.update()
    return root


def _click(view, action):
    rect = next(r for r in view.toolbar_buttons if r[0] == action)
    _, _, x1, y1, x2, y2 = rect
    view._on_toolbar_click(SimpleNamespace(x=(x1+x2)//2, y=(y1+y2)//2))


def test_matching_toolbar_shares_selector_paint_and_order():
    root = _root()
    view = None
    try:
        frame = np.full((120, 180), 130, dtype=np.uint8)
        view = TkBinaryViewer(root, 'Binary Test', frame)
        view.show(frame)
        for i in range(4):
            view.show(np.full_like(frame, i + 131))
        root.update()
        view._render()
        assert view.toolbar.winfo_manager() == 'grid'
        assert tuple((action,label) for action,label,*_ in view.toolbar_buttons) == BINARY_MENU
        assert [name for name, _ in BINARY_MENU[:7]] == [
            'previous','next','zoom_in','zoom_out','fit','save','copy',
        ]
        w = view.toolbar.winfo_width()
        rectangles, height = toolbar_layout(w, 0, BINARY_MENU)
        assert view.toolbar_buttons == rectangles
        expected = np.zeros((height,w,3),dtype=np.uint8)
        draw_toolbar(expected, 0, height, rectangles, view._toolbar_enabled)
        actual = np.asarray(ImageTk.getimage(view._toolbar_photo).convert('RGB'))
        np.testing.assert_array_equal(actual, cv2.cvtColor(expected,cv2.COLOR_BGR2RGB))
        assert view.toolbar.winfo_children() == []  # painted, not legacy buttons
        assert not hasattr(view, 'controls_button')
    finally:
        if view is not None:
            view.close()
        root.destroy()


def test_menu_commands_frame_slider_resize_and_binary_mask_immutable(monkeypatch):
    root = _root()
    view = None
    original = np.zeros((100, 150),dtype=np.uint8)
    original[20:75, 35:110] = 255
    pristine = original.copy()
    for forbidden in ('namedWindow','imshow','waitKey','waitKeyEx','pollKey'):
        monkeypatch.setattr(cv2,forbidden,lambda *args,_key=forbidden,**kwargs: (_ for _ in ()).throw(AssertionError(_key)))
    try:
        view = TkBinaryViewer(root,'Binary Test',original)
        for index in range(5):
            new = original.copy()
            new[0,0] = index + 1
            view.show(new)
        root.update()
        view._render()
        assert view.follow_latest and view.index == 4
        _click(view,'previous')
        assert view.index == 3 and not view.follow_latest
        _click(view,'zoom_in')
        assert view.zoom > 1
        _click(view,'fit')
        assert view.zoom == 1.0
        _click(view,'live')
        assert view.index == 4 and view.follow_latest
        footer_expected=np.zeros((48,view.slider.winfo_width(),3),np.uint8)
        draw_frame_slider(footer_expected,top=0,frame_index=view.index,total_frames=5)
        view._render()
        actual=np.asarray(ImageTk.getimage(view._slider_photo).convert('RGB'))
        np.testing.assert_array_equal(actual,cv2.cvtColor(footer_expected,cv2.COLOR_BGR2RGB))
        # The same footer supports direct scrubbing by click and drag.
        view._on_slider_press(SimpleNamespace(x=20))
        view._on_slider_release(SimpleNamespace(x=20))
        assert view.index == 0 and not view.follow_latest
        view._on_slider_press(SimpleNamespace(x=view.slider.winfo_width()-21))
        view._on_slider_release(SimpleNamespace(x=view.slider.winfo_width()-21))
        assert view.index == 4 and view.follow_latest
        for width,height in ((460,350),(660,450),(380,320)):
            view.window.geometry(f'{width}x{height}+100+120')
            root.update()
            view._render()
            assert view.toolbar.winfo_manager()=='grid'
            assert tuple((a,b) for a,b,*_ in view.toolbar_buttons)==BINARY_MENU
        np.testing.assert_array_equal(original,pristine)
        _click(view,'close')
        assert not view.is_open()
    finally:
        if view is not None:
            view.close()
        root.destroy()


def test_binary_preview_starts_with_toolbar_and_never_shows_guidance_banner():
    """Binary preview has only the toolbar above the image, even on resize."""
    root = _root()
    view = None
    try:
        mask = np.zeros((95, 140), dtype=np.uint8)
        view = TkBinaryViewer(root, 'Binary Test', mask)
        view.show(mask)
        for geometry in ('527x430+80+80', '380x260+80+80',
                         '460x360+80+80', '690x520+80+80'):
            view.window.geometry(geometry)
            root.update()
            view._render()
            root.update()

            assert not hasattr(view, 'guide')
            assert not hasattr(view, '_guide_photo')
            assert view.toolbar.winfo_manager() == 'grid'
            assert view.toolbar.winfo_y() == 0
            assert view.toolbar.winfo_height() > 0
            assert view.canvas.winfo_y() >= (
                view.toolbar.winfo_y() + view.toolbar.winfo_height()
            )
            assert view.canvas.winfo_height() >= 90
            assert view.slider.winfo_y() >= (
                view.canvas.winfo_y() + view.canvas.winfo_height()
            )
            assert view.window.winfo_height() >= 380
            assert view.toolbar.winfo_children() == []
    finally:
        if view is not None:
            view.close()
        root.destroy()
