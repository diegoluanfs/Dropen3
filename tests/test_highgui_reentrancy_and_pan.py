"""Prevent Win32 HighGUI/Tk callback reentry and protect zoom-panning gestures."""
from types import SimpleNamespace
import cv2
import numpy as np
import pytest

from dropen3.ui.frame_picker import FramePicker
from dropen3.ui.guidance import FRAME_SELECT
from dropen3.ui.view_geometry import viewport_transform


@pytest.fixture
def guard(monkeypatch):
    """Any native callback that tries to open a Tk dialog or redraw fails."""
    dispatch = {'active': False}
    previews = []
    def show(name, frame):
        assert not dispatch['active'], 'cv2.imshow called within a HighGUI callback'
        previews.append(frame.copy())
    monkeypatch.setattr(cv2, 'namedWindow', lambda *_: None)
    monkeypatch.setattr(cv2, 'resizeWindow', lambda *_: None)
    monkeypatch.setattr(cv2, 'moveWindow', lambda *_: None)
    monkeypatch.setattr(cv2, 'setMouseCallback', lambda *_: None)
    monkeypatch.setattr(cv2, 'imshow', show)
    monkeypatch.setattr(cv2, 'waitKeyEx', lambda *_: -1)
    monkeypatch.setattr(cv2, 'getWindowProperty', lambda *_: 1)
    owner = SimpleNamespace(winfo_screenwidth=lambda: 1100, winfo_screenheight=lambda: 850)
    picker = FramePicker(owner, 'Video', FRAME_SELECT)
    frame = np.arange(500*700*3, dtype=np.uint32).reshape(500,700,3).astype('uint8')
    picker.show(frame)
    original = frame.copy()
    def native(event, *args):
        dispatch['active'] = True
        try:
            picker._mouse(event, *args)
        finally:
            dispatch['active'] = False
    return picker, native, dispatch, previews, original


def button(picker, action):
    _, _, x1, y1, x2, y2 = next(b for b in picker.toolbar_buttons if b[0] == action)
    return (x1 + x2) // 2, (y1 + y2) // 2


def test_zoom_click_then_drag_renders_only_outside_native_callback(guard):
    picker, native, state, previews, original = guard
    native(cv2.EVENT_LBUTTONDOWN, *button(picker, 'zoom_in'), 0, None)
    assert picker.zoom > 1
    assert len(previews) == 1
    picker._flush_ui_events()
    assert len(previews) == 2
    before = picker.transform.source
    x, y, w, h = picker.transform.display
    center = (x + w // 2, picker.header + y + h // 2)
    source_clicks=[]
    picker.set_callback(lambda *args:source_clicks.append(args))
    native(cv2.EVENT_LBUTTONDOWN, *center, 0, None)
    native(cv2.EVENT_MOUSEMOVE, center[0]-90, center[1]-60, cv2.EVENT_FLAG_LBUTTON, None)
    native(cv2.EVENT_LBUTTONUP, center[0]-90, center[1]-60, 0, None)
    assert picker.pan != (0.5, 0.5)
    assert len(previews) == 2
    picker._flush_ui_events()
    assert picker.transform.source != before
    assert len(previews) == 3
    assert source_clicks == []
    np.testing.assert_array_equal(picker.frame, original)


def test_measurement_callbacks_are_deferred_but_coordinates_preserved(guard):
    picker, native, state, previews, original = guard
    observed=[]
    picker.set_callback(lambda event, x, y, flags, param: observed.append((event,x,y)))
    x, y, w, h = picker.transform.display
    center=(x+w//2, picker.header+y+h//2)
    expected=picker.transform.pixel(center[0], center[1]-picker.header)
    native(cv2.EVENT_LBUTTONDOWN, *center, 0, None)
    assert observed == []
    picker._flush_ui_events()
    assert observed == [(cv2.EVENT_LBUTTONDOWN, *expected)]


def test_native_export_buttons_are_processed_later(monkeypatch, guard):
    from dropen3.ui import frame_picker as mod
    picker, native, state, previews, original = guard
    called=[]
    def save(frame, *args):
        assert not state['active']
        called.append(('save',frame.copy()))
        return 'frame.png'
    def copy(frame):
        assert not state['active']
        called.append(('copy',frame.copy()))
    monkeypatch.setattr(mod, 'save_frame', save)
    monkeypatch.setattr(mod, 'copy_frame_to_clipboard', copy)
    native(cv2.EVENT_LBUTTONDOWN, *button(picker,'save'), 0, None)
    native(cv2.EVENT_LBUTTONDOWN, *button(picker,'copy'), 0, None)
    assert not called
    picker._flush_ui_events()
    assert [action for action,_ in called] == ['save','copy']
    for _,image in called:
        np.testing.assert_array_equal(image,original)


def test_tk_viewport_drag_dismisses_hover_magnifier_and_pans():
    pytest.importorskip('customtkinter')
    from dropen3.ui.viewport import ViewportMixin
    class FakeControl:
        def __init__(self, value):self.value = value
        def get(self):return self.value
        def set(self, value):self.value=value
    class MockWindow(ViewportMixin):
        def __init__(self):
            self.img_result_original=np.zeros((480,640,3),np.uint8)
            self._viewport_frame=self.img_result_original
            self._view_transform,_=viewport_transform(640,480,800,600,3)
            self.zoom_factor=3
            self.roi_zoom=None
            self.pan_x_var=FakeControl(.5)
            self.pan_y_var=FakeControl(.5)
            self.dragging=False
            self.zoom_hover_enabled=True
            self.dismissed=0
            self.redrawn=0
        def hide_zoom_window(self,event=None):self.dismissed+=1
        def _redraw_view(self):self.redrawn+=1
    win=MockWindow()
    down=SimpleNamespace(x=400,y=300,state=0)
    win.on_click_press(down)
    assert win.dragging and win._viewport_pan_active
    assert win.dismissed == 1
    win.on_mouse_move(SimpleNamespace(x=450,y=340))
    assert win.dismissed == 1  # Magnifier must not be recreated during pan.
    win.on_mouse_drag(SimpleNamespace(x=345,y=265))
    assert win.redrawn==1
    assert win.pan_x_var.get() > .5 and win.pan_y_var.get() > .5
    win.on_click_release(SimpleNamespace(x=345,y=265))
    assert not win.dragging and not win._viewport_pan_active


def test_native_event_pumped_by_wait_key_never_draws_reentrantly(monkeypatch, guard):
    picker, native, state, previews, original = guard
    px, py = button(picker, 'zoom_in')
    fired = False
    def wait_key(_delay):
        nonlocal fired
        if not fired:
            fired = True
            native(cv2.EVENT_LBUTTONDOWN, px, py, 0, None)
            assert len(previews) == 1
        return -1
    monkeypatch.setattr(cv2, 'waitKeyEx', wait_key)
    assert picker.wait_key(1) == -1
    assert len(previews) == 2
    assert picker.zoom > 1
