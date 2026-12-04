"""Frame scrubbing and branding must not modify selection coordinates or source pixels."""
import ast
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
from dropen3.ui.frame_picker import FramePicker, SEEK_EVENT
from dropen3.ui.guidance import FRAME_SELECT, BASE_CONFIRM
from dropen3.ui.branding import show_branded_preview, brand_plot_windows

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def picker(monkeypatch):
    images = []
    def create_window(name, flags):
        assert flags == (cv2.WINDOW_NORMAL | cv2.WINDOW_GUI_NORMAL)

    monkeypatch.setattr(cv2, 'namedWindow', create_window)
    monkeypatch.setattr(cv2, 'setMouseCallback', lambda *_: None)
    monkeypatch.setattr(cv2, 'imshow', lambda _, image: images.append(image.copy()))
    monkeypatch.setattr(cv2, 'waitKeyEx', lambda *_: -1)
    monkeypatch.setattr(cv2, 'getWindowProperty', lambda *_: 1)
    owner = SimpleNamespace(winfo_screenwidth=lambda: 800, winfo_screenheight=lambda: 800)
    p = FramePicker(owner, 'test', BASE_CONFIRM)
    return p, images


def test_slider_clicks_drag_and_frame_sync(picker):
    p, images = picker
    original = np.full((1000,400,3), 91, np.uint8)
    p.set_frame_position(0, 101)
    p.show(original)
    points = []
    p.set_callback(lambda _,x,y,*args: points.append((x,y)))
    left,right = p._slider_limits()
    y = p.height - 16
    p._mouse(cv2.EVENT_LBUTTONDOWN, (left+right)//2, y, 0, None)
    assert p.wait_key() == SEEK_EVENT and p.take_seek() == 50
    p.set_frame_position(50,101); p.show(original)
    p._mouse(cv2.EVENT_MOUSEMOVE, right+30, 30, 0, None)
    p._mouse(cv2.EVENT_LBUTTONUP, right+30, 30, 0, None)
    assert p.wait_key() == SEEK_EVENT and p.take_seek() == 100
    assert points == []
    p.set_frame_position(100,101); p.show(original)
    dx,dy,w,h = p.transform.display
    assert p.header+dy+h <= p.height-p.footer
    p._mouse(cv2.EVENT_LBUTTONDOWN,dx+w//2,p.header+dy+h//2,0,None)
    assert points == []  # Native callback cannot enter Tk/measurement GUI.
    p._flush_ui_events()
    assert points == [p.transform.pixel(dx+w//2,dy+h//2)]
    assert np.all(original==91)
    assert np.all(images[-1][p.header+dy:p.header+dy+h,dx:dx+w]==91)
    # No extra logo strip is embedded inside child windows.
    assert p.logo_height == 0
    assert p.header == p.guidance_height + p.toolbar_height


def test_slider_single_frame_and_keyboard(picker, monkeypatch):
    p,_ = picker
    p.set_frame_position(0,1); p.show(np.zeros((40,40,3),np.uint8))
    p._mouse(cv2.EVENT_LBUTTONDOWN,p.width-1,p.height-1,0,None)
    p._mouse(cv2.EVENT_LBUTTONUP,p.width-1,p.height-1,0,None)
    assert p.take_seek() is None
    monkeypatch.setattr(cv2,'waitKeyEx',lambda *_: 2555904)
    assert p.wait_key()==2555904


def test_binary_preview_keeps_original_mask(monkeypatch):
    mask = np.arange(80,dtype=np.uint8).reshape(8,10)
    before = mask.copy(); images=[]
    monkeypatch.setattr(cv2,'imshow',lambda name,image:images.append(image.copy()))
    windows = []
    monkeypatch.setattr(
        cv2, 'namedWindow',
        lambda name, flags: windows.append((name, flags))
    )
    show_branded_preview('mask',mask)
    assert windows == [
        ('mask', cv2.WINDOW_AUTOSIZE | cv2.WINDOW_GUI_NORMAL)
    ]
    np.testing.assert_array_equal(mask,before)
    # The binary diagnostic must be presented without any image-space banner.
    np.testing.assert_array_equal(images[0], mask)


@pytest.mark.parametrize('filename,expected', [('hysteresis.py',2),('impact.py',3)])
def test_every_multistep_video_selector_uses_shared_stage_and_frame_navigation(filename,expected):
    tree=ast.parse((ROOT/'dropen3/workflows'/filename).read_text(encoding='utf-8'))
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and
           isinstance(n.func,ast.Name) and n.func.id=='select_video_setup']
    assert len(calls)==expected
    helper=(ROOT/'dropen3/ui/stage_selection.py').read_text(encoding='utf-8')
    assert 'set_frame_position(index, total)' in helper
    assert 'STAGE_PREVIOUS' in helper and 'STAGE_NEXT' in helper
    assert 'frame_direction(key)' in helper


def test_plot_branding_does_not_modify_figure(monkeypatch):
    from matplotlib._pylab_helpers import Gcf
    from dropen3.ui import branding
    windows=[SimpleNamespace(iconphoto=True),SimpleNamespace(iconphoto=True)]
    monkeypatch.setattr(Gcf,'get_all_fig_managers',lambda:[SimpleNamespace(window=w) for w in windows])
    calls=[]
    monkeypatch.setattr(branding,'try_window_icon',calls.append)
    brand_plot_windows(None)
    assert calls==windows
