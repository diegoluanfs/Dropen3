"""Headless behavior tests for the presentation-only interaction patch."""
import importlib.util
import sys
import types

import cv2
import numpy as np
import pytest

from dropen3.ui.navigation import frame_direction, step_index, tk_frame_direction
from dropen3.ui.view_geometry import viewport_transform, render_pixels, next_zoom, ZOOM_STEP, MAX_ZOOM
from dropen3.ui.frame_picker import FramePicker


@pytest.mark.parametrize('shape', [(2160, 3840), (3840, 2160), (720, 480), (1, 1)])
def test_fit_bounds_and_original_pixels(shape):
    w, h = shape
    transform, _ = viewport_transform(w, h, 900, 620)
    assert transform.source == (0, 0, w, h)
    x, y, dw, dh = transform.display
    assert 0 <= x and x + dw <= 900 and 0 <= y and y + dh <= 620
    assert abs(dw - w * min(900/w, 620/h)) <= 1
    assert abs(dh - h * min(900/w, 620/h)) <= 1


def test_nearest_neighbor_preserves_every_original_color():
    frame = np.array([[[0, 0, 0], [0, 0, 255]], [[0, 255, 0], [255, 0, 0]]], np.uint8)
    before = frame.copy()
    transform, _ = viewport_transform(2, 2, 20, 20)
    rendered = render_pixels(frame, transform)
    np.testing.assert_array_equal(rendered, frame.repeat(10, axis=0).repeat(10, axis=1))
    np.testing.assert_array_equal(frame, before)
    for y in range(20):
        for x in range(20):
            px, py = transform.pixel(x, y)
            np.testing.assert_array_equal(rendered[y, x], frame[py, px])


def test_zoom_saturates_then_immediately_decreases():
    z = 1.0
    for _ in range(100):
        z = next_zoom(z, ZOOM_STEP)
    assert z == MAX_ZOOM
    assert next_zoom(z, 1 / ZOOM_STEP) < z
    for _ in range(100):
        z = next_zoom(z, 1 / ZOOM_STEP)
    assert z == 1
    assert next_zoom(next_zoom(z, ZOOM_STEP), 1 / ZOOM_STEP) == pytest.approx(z)


def test_portrait_zoom_expands_preview_instead_of_only_cropping():
    fit, _ = viewport_transform(1080, 1920, 900, 620)
    large, _ = viewport_transform(1080, 1920, 900, 620, 2)
    assert large.display[2] > fit.display[2]
    assert large.source[3] - large.source[1] < 1920


def test_cursor_anchor_and_nested_selection_preserve_image_coordinates():
    initial, _ = viewport_transform(1920, 1080, 960, 600, 2)
    x, y = 550, 330
    original = initial.pixel(x, y)
    zoomed, _ = viewport_transform(1920, 1080, 960, 600, 3, anchor=(*original, x, y))
    assert max(abs(a-b) for a,b in zip(original,zoomed.pixel(x,y))) <= 1
    r = zoomed.selection((200, 150), (500, 350))
    nested, _ = viewport_transform(1920, 1080, 960, 600, roi=r)
    assert nested.source == r
    assert nested.selection((nested.display[0], nested.display[1]), (nested.display[0]+nested.display[2]-1, nested.display[1]+nested.display[3]-1)) == r


def test_letterbox_clicks_ignored_and_pan_clamped():
    fit, _ = viewport_transform(100, 300, 800, 600)
    assert fit.pixel(0, 300) is None
    assert fit.pixel(400, 300) is not None
    zoomed, _ = viewport_transform(100, 300, 800, 600, 32, pan=(-4, 15))
    assert zoomed.source[0] == 0 and zoomed.source[3] == 300


@pytest.mark.parametrize('key,expected', [(ord('a'),-1),(ord('A'),-1),(ord('d'),1),(ord('D'),1),
    (2424832,-1),(2555904,1),(65361,-1),(65363,1),(16777234,-1),(16777236,1),(27,0),(81,0),(83,0)])
def test_opencv_full_keycodes(key, expected):
    assert frame_direction(key) == expected


def test_tk_and_frame_limits():
    assert [tk_frame_direction(k) for k in ['a','A','Left','d','D','Right','Up']] == [-1,-1,-1,1,1,1,0]
    assert step_index(0, 45, -1) == 0
    assert step_index(44, 45, 1) == 44
    assert step_index(2, 45, 1) == 3


def test_picker_maps_callback_to_original_without_gui(monkeypatch):
    callbacks, previews = {}, []
    monkeypatch.setattr(cv2, 'namedWindow', lambda *args: None)
    monkeypatch.setattr(cv2, 'setMouseCallback', lambda name, cb: callbacks.update({name: cb}))
    monkeypatch.setattr(cv2, 'imshow', lambda name, frame: previews.append(frame.copy()))
    owner = types.SimpleNamespace(winfo_screenwidth=lambda: 800, winfo_screenheight=lambda: 800)
    picker = FramePicker(owner, 'test')
    frame = np.ones((1200, 300, 3), np.uint8)
    picker.show(frame)
    assert previews[-1].shape == (620,700,3)
    points = []
    picker.set_callback(lambda event,x,y,flags,param: points.append((x,y)))
    x, y = 350, 310
    expected = picker.transform.pixel(x,y-picker.header)
    callbacks['test'](cv2.EVENT_LBUTTONDOWN,x,y,0,None)
    picker._flush_ui_events()
    assert points == [expected]
    callbacks['test'](cv2.EVENT_MOUSEWHEEL,x,y,120<<16,None)
    picker._flush_ui_events()
    assert picker.zoom > 1
    callbacks['test'](cv2.EVENT_LBUTTONDOWN,x,y,0,None)
    picker._flush_ui_events()
    assert max(abs(a-b) for a,b in zip(expected,points[-1])) <= 1
    callbacks['test'](cv2.EVENT_MOUSEWHEEL,x,y,(((-120)&0xffff)<<16),None)
    picker._flush_ui_events()
    assert picker.zoom == pytest.approx(1.0)
    np.testing.assert_array_equal(frame, np.ones_like(frame))


@pytest.fixture
def media_module():
    # Same import-only stub approach as the scientific reference suite.
    if 'customtkinter' not in sys.modules and importlib.util.find_spec('customtkinter') is None:
        fake = types.ModuleType('customtkinter')
        fake.CTk = type('CTk', (object,), {})
        fake.set_appearance_mode = lambda *_: None
        fake.set_default_color_theme = lambda *_: None
        sys.modules['customtkinter'] = fake
        try:
            from dropen3.workflows.media import MediaMixin
            yield MediaMixin
        finally:
            sys.modules.pop('customtkinter', None)
    else:
        from dropen3.workflows.media import MediaMixin
        yield MediaMixin


def test_preview_navigation_pauses_and_retains_zoom(media_module):
    class Preview(media_module):
        def __init__(self):
            self._active_media_view = 'analysis'
            self.cap = object(); self.total_frames = 3; self.current_frame_idx = 1
            self.analysis_active = self.vel_active = False
            self.video_playing = True; self.after_id = 'scheduled'; self.zoom_factor = 8
            self.cancelled = []; self.frames = []; self.slider = []; self.status = []
            self.btn_play = types.SimpleNamespace(configure=lambda **kw: None)
            self.lbl_frame_counter = types.SimpleNamespace(configure=lambda **kw: self.status.append(kw['text']))
            self.lbl_status = types.SimpleNamespace(configure=lambda **kw: None)
            self.video_slider_var = types.SimpleNamespace(set=self.slider.append)
        def after_cancel(self, item): self.cancelled.append(item)
        def show_frame(self): self.frames.append(self.current_frame_idx); return True
    p = Preview()
    event = lambda key, kind='Label': types.SimpleNamespace(keysym=key,widget=types.SimpleNamespace(winfo_class=lambda:kind))
    # Analysis Home must not respond to Home-only playback buttons or A/D.
    assert p._on_frame_key(event('Right')) is None
    assert p.current_frame_idx == 1 and p.frames == [] and p.slider == []
    assert p.video_playing and p.after_id == 'scheduled'
    p.next_frame(); assert p.current_frame_idx == 1 and p.frames == []
    p._on_frame_key(event('a')); assert p.current_frame_idx == 1
    # The analysis inspection slider remains independently available when paused.
    p.on_slider_move(0)
    assert p.current_frame_idx == 0 and p.frames == [0]
    assert p.status[-1] == 'Frame: 0 / 2'
    assert not p.video_playing and p.cancelled == ['scheduled'] and p.after_id is None
    p._on_frame_key(event('d','Entry')); assert p.current_frame_idx == 0
    p.analysis_active = True; p.next_frame(); assert p.current_frame_idx == 0
    assert p.zoom_factor == 8


@pytest.mark.parametrize('size', [(23,22),(17,19),(31,21),(20,20)])
def test_fractional_magnification_matches_click_mapping(size):
    frame = np.arange(24, dtype=np.uint8).reshape(6, 4)
    t, _ = viewport_transform(4, 6, *size)
    rendered = render_pixels(frame, t)
    x, y, dw, dh = t.display
    for row in range(dh):
        for col in range(dw):
            px, py = t.pixel(x + col, y + row)
            assert rendered[row, col] == frame[py, px]
