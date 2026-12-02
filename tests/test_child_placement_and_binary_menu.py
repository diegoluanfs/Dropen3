"""Regression tests for child window placement and stable binary controls."""
from __future__ import annotations

import re
import tkinter as tk

import numpy as np
import pytest

from dropen3.ui.branding import (
    calculate_child_geometry, position_child_window, place_binary_preview,
)
from dropen3.ui.tk_binary_viewer import TkBinaryViewer, PANEL_BG, BINARY_MENU


def _assert_native_window_is_at_target(window, expected_x, expected_y):
    """Compare the intended location in the coordinate system actually used.

    On Windows, `wm geometry` can report the outer decorated window while
    `winfo_rootx/y` refer to its client area's screen position (e.g. +8 px X,
    +31 px Y).  Either coordinate system may be the one deliberately aligned
    by `position_child_window`; never compare a native frame offset to a
    client-area target as though the two coordinates were identical.
    """
    outer = re.fullmatch(
        r"\d+x\d+([+-]\d+)([+-]\d+)", window.wm_geometry(),
    )
    assert outer is not None, f"Unexpected Tk window geometry: {window.wm_geometry()}"
    outer_x, outer_y = (int(outer.group(1)), int(outer.group(2)))
    client_x, client_y = (window.winfo_rootx(), window.winfo_rooty())
    # A successful placement aligns either the native frame or the client
    # origin. This is a 2-pixel layout-rounding tolerance, not a workaround
    # for the Windows 8-pixel/31-pixel border and title-bar insets.
    assert min(abs(client_x - expected_x), abs(outer_x - expected_x)) <= 2, (
        f"X placement: target={expected_x}, native={outer_x}, client={client_x}"
    )
    assert min(abs(client_y - expected_y), abs(outer_y - expected_y)) <= 2, (
        f"Y placement: target={expected_y}, native={outer_y}, client={client_y}"
    )


@pytest.mark.parametrize('wm_pos,client_pos,target', [
    ((288, 240), (296, 271), (288, 240)),  # Windows native frame centered
    ((280, 209), (288, 240), (288, 240)),  # Tk client area centered
    ((288, 240), (288, 240), (288, 240)),  # Linux / no decoration offset
])
def test_native_position_check_distinguishes_frame_and_client(wm_pos, client_pos, target):
    """Native decorations must not create false placement failures."""
    from types import SimpleNamespace
    frame_x, frame_y = wm_pos
    window = SimpleNamespace(
        wm_geometry=lambda: f'400x300+{frame_x}+{frame_y}',
        winfo_rootx=lambda: client_pos[0],
        winfo_rooty=lambda: client_pos[1],
    )
    _assert_native_window_is_at_target(window, *target)


def test_native_position_check_rejects_a_genuinely_misplaced_child():
    """The native-offset adjustment must not hide real positioning errors."""
    from types import SimpleNamespace
    window = SimpleNamespace(
        wm_geometry=lambda: '400x300+335+300',
        winfo_rootx=lambda: 343,
        winfo_rooty=lambda: 331,
    )
    with pytest.raises(AssertionError):
        _assert_native_window_is_at_target(window, 288, 240)


@pytest.mark.parametrize('origin,parent_size,screen,child_size', [
    ((100, 90), (1120, 770), (1920, 1080), (460, 340)),
    ((200, 120), (900, 620), (1920, 1080), (750, 590)),
    ((0, 0), (1024, 700), (1024, 768), (650, 530)),
])
def test_centered_dialogs_are_relative_to_parent(origin, parent_size, screen, child_size):
    w, h, x, y = calculate_child_geometry(
        *origin, *parent_size, *screen, *child_size,
    )
    assert (w, h) == child_size
    assert x == max(16, min(origin[0] + (parent_size[0] - w)//2, screen[0]-w-16))
    assert y == max(16, min(origin[1] + (parent_size[1] - h)//2, screen[1]-h-16))


def test_different_parent_location_changes_dialog_location():
    a = calculate_child_geometry(120, 90, 1100, 760, 1920, 1080, 460, 340)
    b = calculate_child_geometry(220, 180, 1100, 760, 1920, 1080, 460, 340)
    assert (b[2]-a[2], b[3]-a[3]) == (100,90)


def test_child_geometry_clamps_large_windows_onscreen():
    w,h,x,y = calculate_child_geometry(1500, 870, 1100, 760, 1920, 1080, 2400, 1600)
    assert 0 < w <= 1920-32 and 0 < h <= 1080-32
    assert 16 <= x <= 1920-w-16 and 16 <= y <= 1080-h-16


def test_unknown_placement_mode_is_rejected():
    with pytest.raises(ValueError):
        calculate_child_geometry(0,0,800,600,1920,1080,400,300,mode='bad')


def test_real_tk_dialog_and_binary_preview_are_placed_over_parent():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip('Graphical display unavailable')
    try:
        screen_w,screen_h = root.winfo_screenwidth(),root.winfo_screenheight()
        parent_w=min(850, max(450,screen_w-100))
        parent_h=min(610, max(360,screen_h-100))
        root.geometry(f'{parent_w}x{parent_h}+55+50')
        root.update()
        child=tk.Toplevel(root)
        position_child_window(child,root,400,300)
        child.update()
        _,_,expected_x,expected_y=calculate_child_geometry(
            root.winfo_rootx(),root.winfo_rooty(),root.winfo_width(),root.winfo_height(),
            screen_w,screen_h,400,300,
        )
        _assert_native_window_is_at_target(child, expected_x, expected_y)
        child.destroy()

        first=np.zeros((80,120),dtype=np.uint8)
        viewer=TkBinaryViewer(root,'Binary Video Test',first)
        viewer.show(first)
        root.update()
        assert viewer.window.winfo_width() < root.winfo_width()
        assert viewer.window.winfo_height() < root.winfo_height()
        assert viewer.window.winfo_rootx() > root.winfo_rootx()
        assert viewer.window.winfo_rooty() > root.winfo_rooty()
        assert viewer.toolbar.cget('bg')==PANEL_BG
        assert viewer.toolbar.winfo_manager()=='grid'
        viewer._render()
        assert tuple((a,b) for a,b,*_ in viewer.toolbar_buttons) == BINARY_MENU
        for dx in (0,15,30):
            viewer.window.geometry(f'460x320+{70+dx}+90')
            root.update()
            assert viewer.toolbar.winfo_manager()=='grid'
        assert not hasattr(viewer, 'guide')
        viewer.close()
    finally:
        root.destroy()


def test_plot_window_is_only_centered_once(monkeypatch):
    """A user-dragged Matplotlib figure must not jump back on later plots."""
    from types import SimpleNamespace
    from matplotlib._pylab_helpers import Gcf
    from dropen3.ui import branding

    try:
        owner=tk.Tk()
    except tk.TclError:
        pytest.skip('Graphical display unavailable')
    try:
        owner.geometry('750x560+60+70')
        owner.update()
        plot=tk.Toplevel(owner)
        plot.geometry('480x320')
        plot.update()
        manager=SimpleNamespace(window=plot)
        monkeypatch.setattr(Gcf,'get_all_fig_managers', lambda: [manager])
        monkeypatch.setattr(branding,'try_window_icon', lambda window: None)
        branding.brand_plot_windows(None,owner=owner)
        owner.update()
        _,_,x,y=calculate_child_geometry(
            owner.winfo_rootx(),owner.winfo_rooty(),owner.winfo_width(),owner.winfo_height(),
            owner.winfo_screenwidth(),owner.winfo_screenheight(),480,320,
        )
        _assert_native_window_is_at_target(plot, x, y)
        assert manager._dropen3_parent_positioned
        plot.geometry('480x320+110+120')
        owner.update()
        # The user-moved position is measured after Tk/Windows has applied
        # window decorations; it need not equal the geometry string's +110+120.
        moved_client = (plot.winfo_rootx(), plot.winfo_rooty())
        moved_outer = plot.wm_geometry()
        branding.brand_plot_windows(None,owner=owner)
        owner.update()
        assert (plot.winfo_rootx(), plot.winfo_rooty()) == moved_client
        assert plot.wm_geometry() == moved_outer
    finally:
        owner.destroy()


def test_plot_position_compensates_windows_titlebar_and_resize_border(monkeypatch):
    """On Windows, winfo_root{x,y} may differ from requested outer geometry."""
    from types import SimpleNamespace
    from matplotlib._pylab_helpers import Gcf
    from dropen3.ui import branding

    try:
        owner = tk.Tk()
    except tk.TclError:
        pytest.skip('Graphical display unavailable')
    try:
        owner.geometry('750x560+60+70')
        owner.update()
        plot = tk.Toplevel(owner)
        plot.geometry('480x320')
        plot.update()
        actual_rootx = plot.winfo_rootx
        actual_rooty = plot.winfo_rooty

        # Model Windows native borders (8 px left, 31 px title bar). The
        # geometry setter positions the native frame, but winfo_rootx/y
        # report the shifted client area. A TkAgg backend may also have a
        # requested size that differs from its already mapped size.
        monkeypatch.setattr(plot, 'winfo_rootx', lambda: actual_rootx() + 8)
        monkeypatch.setattr(plot, 'winfo_rooty', lambda: actual_rooty() + 31)
        monkeypatch.setattr(plot, 'winfo_reqwidth', lambda: 544)
        monkeypatch.setattr(plot, 'winfo_reqheight', lambda: 400)

        manager = SimpleNamespace(window=plot)
        monkeypatch.setattr(Gcf, 'get_all_fig_managers', lambda: [manager])
        monkeypatch.setattr(branding, 'try_window_icon', lambda window: None)
        branding.brand_plot_windows(None, owner=owner)
        owner.update()

        _, _, target_x, target_y = calculate_child_geometry(
            owner.winfo_rootx(), owner.winfo_rooty(),
            owner.winfo_width(), owner.winfo_height(),
            owner.winfo_screenwidth(), owner.winfo_screenheight(),
            480, 320,
        )
        assert abs(plot.winfo_rootx() - target_x) <= 1
        assert abs(plot.winfo_rooty() - target_y) <= 1
        assert manager._dropen3_parent_positioned is True

        # Later branding calls must never move a plot the user has dragged.
        plot.geometry('480x320+110+120')
        owner.update()
        moved = (plot.winfo_rootx(), plot.winfo_rooty())
        branding.brand_plot_windows(None, owner=owner)
        owner.update()
        assert (plot.winfo_rootx(), plot.winfo_rooty()) == moved
    finally:
        owner.destroy()


def test_native_titlebar_correction_near_screen_edge_never_requests_negative_offset(monkeypatch):
    """Tk interprets '-Y' as distance from bottom, not offscreen absolute Y."""
    try:
        owner = tk.Tk()
    except tk.TclError:
        pytest.skip('Graphical display unavailable')
    try:
        owner.geometry('430x350+0+0')
        owner.update()
        child = tk.Toplevel(owner)
        child.geometry('480x320')
        child.update()
        rootx, rooty = child.winfo_rootx, child.winfo_rooty
        monkeypatch.setattr(child, 'winfo_rootx', lambda: rootx() + 8)
        monkeypatch.setattr(child, 'winfo_rooty', lambda: rooty() + 31)
        position_child_window(child, owner, 480, 320)
        owner.update()
        # The platform title bar may prevent perfect client alignment at the
        # top edge, but the dialog must not jump to the opposite screen edge.
        assert 0 <= child.winfo_x() <= child.winfo_screenwidth() - 480
        assert 0 <= child.winfo_y() <= child.winfo_screenheight() - 320
    finally:
        owner.destroy()
