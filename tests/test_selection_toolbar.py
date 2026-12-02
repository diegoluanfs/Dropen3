"""Regression tests for the permanent toolbar inside image/video selectors."""
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from dropen3.ui.frame_picker import FramePicker, SEEK_EVENT
from dropen3.ui.guidance import FRAME_SELECT, BASE_AUTO, BASE_CONFIRM, ROI, REVIEW_ROI
from dropen3.ui.selection_toolbar import toolbar_layout


@pytest.fixture
def selection(monkeypatch):
    previews = []
    monkeypatch.setattr(cv2, 'namedWindow', lambda *_: None)
    monkeypatch.setattr(cv2, 'resizeWindow', lambda *_: None)
    monkeypatch.setattr(cv2, 'moveWindow', lambda *_: None)
    monkeypatch.setattr(cv2, 'setMouseCallback', lambda *_: None)
    monkeypatch.setattr(cv2, 'imshow', lambda _n, canvas: previews.append(canvas.copy()))
    monkeypatch.setattr(cv2, 'getWindowProperty', lambda *_: 1)
    monkeypatch.setattr(cv2, 'waitKeyEx', lambda *_: -1)
    owner = SimpleNamespace(winfo_screenwidth=lambda: 1152, winfo_screenheight=lambda: 900)

    def make_picker(instructions=FRAME_SELECT, count=12, index=3):
        picker = FramePicker(owner, 'Selection', instructions)
        picker.set_frame_position(index, count)
        picker.show(np.full((360, 580, 3), 89, dtype=np.uint8))
        return picker

    return make_picker, previews


def press(picker, action):
    _, _, x1, y1, x2, y2 = next(b for b in picker.toolbar_buttons if b[0] == action)
    picker._mouse(cv2.EVENT_LBUTTONDOWN, (x1+x2)//2, (y1+y2)//2, 0, None)
    picker._flush_ui_events()


def test_toolbar_is_below_banner_and_above_image_and_preserves_pixels(selection):
    make, previews = selection
    p = make()
    assert p.guidance_height > 0 and p.toolbar_height > 0
    assert p.header == p.guidance_height + p.toolbar_height
    band = previews[-1][p.guidance_height:p.header]
    assert np.any(band != 0)
    x, y, w, h = p.transform.display
    assert p.header + y + h <= p.height - p.footer
    assert np.all(previews[-1][p.header+y:p.header+y+h, x:x+w] == 89)
    assert p.logo_height == 0
    assert {b[1] for b in p.toolbar_buttons} >= {"Previous", "Next", "Zoom +", "Zoom -", "Fit", "Confirm", "Cancel"}


def test_toolbar_controls_map_to_existing_keyboard_actions_without_measurement_clicks(selection):
    make, _ = selection
    p = make()
    measured = []
    p.set_callback(lambda event, x, y, flags, param: measured.append((x, y)))
    for action, expected in (("previous", ord('a')), ("next", ord('d')),
                             ("confirm", 13), ("cancel", 27)):
        press(p, action)
        assert p.wait_key() == expected
    assert measured == []
    assert p.frame_index == 3  # workflow owns frame decoding and position changes


def test_toolbar_zoom_and_fit_work_and_keep_measurement_frame_intact(selection):
    make, previews = selection
    p = make()
    old_frame = p.frame.copy()
    press(p, "zoom_in")
    assert p.zoom > 1
    press(p, "zoom_out")
    assert p.zoom == pytest.approx(1)
    press(p, "zoom_in")
    press(p, "fit")
    assert p.zoom == pytest.approx(1)
    assert p.pan == (0.5, 0.5)
    np.testing.assert_array_equal(p.frame, old_frame)
    assert len(previews) >= 5
    # The banner/toolbar do not generate pointer callbacks.
    clicked = []
    p.set_callback(lambda *args: clicked.append(args))
    press(p, "fit")
    assert not clicked


def test_toolbar_respects_endpoint_limits_and_clicks_on_video_slider(selection):
    make, _ = selection
    p = make(index=0)
    assert not p._toolbar_enabled('previous')
    press(p, 'previous')
    assert p._pending_key is None
    p.set_frame_position(11,12)
    assert not p._toolbar_enabled('next')
    press(p, 'next')
    assert p._pending_key is None
    p._mouse(cv2.EVENT_LBUTTONDOWN, p._slider_limits()[0], p.height - 15, 0, None)
    assert p.wait_key() == SEEK_EVENT
    assert p.take_seek() == 0


@pytest.mark.parametrize('guidance,expected', [
    (ROI, 13), (BASE_CONFIRM, 13), (REVIEW_ROI, ord('y')),
])
def test_confirm_uses_existing_selection_protocol(selection, guidance, expected):
    make, _ = selection
    p = make(guidance, count=0, index=0)
    press(p, 'confirm')
    assert p.wait_key() == expected
    press(p, 'reset')
    assert p.wait_key() == ord('r')


def test_auto_base_requires_two_clicks_no_early_confirm(selection):
    make, _ = selection
    p = make(BASE_AUTO, count=0, index=0)
    assert 'confirm' not in {b[0] for b in p.toolbar_buttons}
    assert 'cancel' in {b[0] for b in p.toolbar_buttons}


def test_roi_drag_release_across_toolbar_preserves_clip_callback(selection):
    make, _ = selection
    p = make(ROI, count=0, index=0)
    events = []
    p.set_callback(lambda ev, x, y, flags, param: events.append((ev, x, y)), clip_drag=True)
    dx, dy, dw, dh = p.transform.display
    p._mouse(cv2.EVENT_LBUTTONDOWN, dx+dw//2, p.header+dy+dh//2, 0, None)
    p._mouse(cv2.EVENT_LBUTTONUP, dx+dw//2, p.guidance_height+8, 0, None)
    p._flush_ui_events()
    assert [event[0] for event in events] == [cv2.EVENT_LBUTTONDOWN, cv2.EVENT_LBUTTONUP]
    assert events[-1][2] == 0  # clipped to the top edge of image, not toolbar geometry


def test_buttons_wrap_without_overflow_for_narrow_windows():
    buttons, height = toolbar_layout(200, 100, (
        ('previous','Previous'),('next','Next'),('zoom_in','Zoom +'),
        ('zoom_out','Zoom -'),('fit','Fit'),('confirm','Confirm'),('cancel','Cancel'),
    ))
    assert height > 49
    assert all(0 <= x1 < x2 <= 200 for _, _, x1, y1, x2, y2 in buttons)
    assert len({y1 for _,_,_x1,y1,_x2,_y2 in buttons}) > 1
