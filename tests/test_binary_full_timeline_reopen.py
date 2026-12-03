"""Keep the binary seek ruler on the source-video timeline after close/reopen."""
from __future__ import annotations

from collections import deque
from pathlib import Path
from types import SimpleNamespace
import tkinter as tk

import cv2
import numpy as np
import pytest
from PIL import ImageTk

from dropen3.ui.binary_viewer import show_binary_preview, on_binary_visibility_changed
from dropen3.ui.tk_binary_viewer import TkBinaryViewer
from dropen3.ui.selection_toolbar import draw_frame_slider


class Capture:
    def __init__(self, position, frames):
        self.position = position
        self.frames = frames
    def get(self, prop):
        if prop == cv2.CAP_PROP_POS_FRAMES:
            return self.position
        if prop == cv2.CAP_PROP_FRAME_COUNT:
            return self.frames
        raise AssertionError(prop)


def test_dispatch_uses_source_video_length_not_cached_mask_history(monkeypatch):
    from dropen3.ui import tk_binary_viewer
    created = []
    class Viewer:
        def __init__(self, owner, name, first):
            self.ids = []
            self.counts = []
            self.frames = []
            created.append(self)
        def is_open(self): return True
        def set_frame_index(self, frame_id): self.ids.append(frame_id)
        def set_total_frames(self, count): self.counts.append(count)
        def show(self, frame): self.frames.append(frame.copy())
    monkeypatch.setattr(tk_binary_viewer, 'TkBinaryViewer', Viewer)
    cap=Capture(121, 700)
    owner=SimpleNamespace(current_mode='HIS', cap_histerese=cap, _binary_viewers={})
    mask = np.full((14,19), 255, dtype=np.uint8)
    pristine=mask.copy()
    show_binary_preview(owner, 'Binary Video WLS', mask)
    assert created[0].ids == [121]
    assert created[0].counts == [700]
    assert owner._analysis_processed_frame_index == 120
    cap.position = 130
    show_binary_preview(owner, 'Binary Video WLS', mask)
    assert created[0].ids == [121,130] and created[0].counts == [700,700]
    np.testing.assert_array_equal(mask,pristine)


def test_seek_maps_full_video_coordinates_to_closest_cached_mask():
    view = TkBinaryViewer.__new__(TkBinaryViewer)
    view.history=deque([np.zeros((3,4),np.uint8)]*4)
    view.frame_ids=deque([55,61,72,73])  # Sparse processing history, 1-based OpenCV.
    view.total_frames=500
    view.index=3
    selections=[]
    view._select_index=selections.append
    view.slider=SimpleNamespace(winfo_width=lambda:521)
    assert view._display_video_index() == 72
    assert view._display_video_count() == 500
    # 0-based frame 60 maps to frame ID 61 in the *cache*, not history index 60.
    view._seek_from_event(SimpleNamespace(x=20 + round(60/499 * (521-41))))
    assert selections == [1]
    view._seek_from_event(SimpleNamespace(x=521-21))  # Unprocessed future -> last cached.
    assert selections[-1] == 3


def test_cache_eviction_does_not_change_total_video_frames():
    view=TkBinaryViewer.__new__(TkBinaryViewer)
    view.history=deque([np.zeros((3,4),np.uint8)]*2,maxlen=2)
    view.frame_ids=deque([144,145],maxlen=2)
    view.total_frames=940
    view.index=1
    assert view._display_video_index() == 144
    assert view._display_video_count() == 940


def test_fallback_to_original_video_metadata_when_analysis_capture_is_missing(monkeypatch):
    from dropen3.ui import tk_binary_viewer
    class FakeViewer:
        def __init__(self, owner, name, first): self.count=None;self.position=None
        def is_open(self):return True
        def set_total_frames(self, count):self.count=count
        def set_frame_index(self, pos):self.position=pos
        def show(self, frame): pass
    monkeypatch.setattr(tk_binary_viewer, 'TkBinaryViewer', FakeViewer)
    owner=SimpleNamespace(_binary_viewers={}, _original_total_frames=350,
                          _analysis_processed_frame_index=129)
    show_binary_preview(owner,'Binary Video Impact',np.zeros((8,10),np.uint8))
    viewer=owner._binary_viewers['Binary Video Impact']
    assert viewer.count==350 and viewer.position==130


def test_reenable_displays_latest_scientific_mask_without_restarting_capture(monkeypatch):
    from dropen3.ui import tk_binary_viewer
    events=[]
    class FakeViewer:
        def __init__(self, owner, name, first):
            self.closed=False
            self.owner=owner
            self.name=name
            events.append(('open',name))
        def is_open(self): return not self.closed
        def set_total_frames(self,count):events.append(('total',count))
        def set_frame_index(self,position):events.append(('position',position))
        def show(self,mask):events.append(('mask',int(mask[0,0])))
        def close(self): self.closed=True;events.append(('close',self.name))
    monkeypatch.setattr(tk_binary_viewer,'TkBinaryViewer',FakeViewer)

    class BooleanFlag:
        """Exercise the visibility contract without starting a Tcl interpreter."""
        def __init__(self, value):
            self.value = bool(value)

        def get(self):
            return self.value

        def set(self, value):
            self.value = bool(value)

    flag=BooleanFlag(True)
    cap=Capture(75,800)
    owner=SimpleNamespace(show_binary_var=flag,current_mode='HIS',cap_histerese=cap,
                          _binary_viewers={},ultimo_bin_img=np.full((7,11),2,np.uint8))
    show_binary_preview(owner,'Binary Video WLS',owner.ultimo_bin_img)
    assert events[-2:]==[('position',75),('mask',2)]
    flag.set(False)
    on_binary_visibility_changed(owner)
    assert events[-1]==('close','Binary Video WLS')
    # The scientific pipeline kept working with the preview closed.
    cap.position=147
    owner.ultimo_bin_img=np.full((7,11),8,np.uint8)
    assert flag.get() is False
    assert len(owner._binary_viewers)==1  # Closed object stays registered until next render.
    flag.set(True)
    on_binary_visibility_changed(owner)
    assert events[-3:]==[('total',800),('position',147),('mask',8)]
    assert len([e for e in events if e[0]=='open']) == 2
    assert cap.position==147  # No .set() or .read() on the scientific capture.


def test_checkbox_callback_is_connected_for_both_analysis_modes():
    settings=(Path(__file__).resolve().parents[1]/'dropen3/ui/settings.py').read_text(encoding='utf-8')
    assert settings.count('command=self._on_show_binary_toggle')==2
    assert 'on_binary_visibility_changed(self)' in settings


def test_full_video_slider_and_reopen_on_real_tk_windows():
    try:
        root=tk.Tk()
    except tk.TclError:
        pytest.skip('No graphical display')
    try:
        root.geometry('720x550+45+45')
        root.current_mode='HIS'
        root.cap_histerese=Capture(271,1000)
        root.show_binary_var=tk.BooleanVar(master=root,value=True)
        root.ultimo_bin_img=np.full((45,70),70,np.uint8)
        name='Binary Video WLS'
        show_binary_preview(root,name,root.ultimo_bin_img)
        root.update()
        view=root._binary_viewers[name]
        view._render()
        assert view.total_frames==1000
        assert view._display_video_index()==270
        assert view.counter_var.get()=='Frame 271 / 1000'
        expected=np.zeros((48,view.slider.winfo_width(),3),np.uint8)
        draw_frame_slider(expected,top=0,frame_index=270,total_frames=1000)
        actual=np.asarray(ImageTk.getimage(view._slider_photo).convert('RGB'))
        np.testing.assert_array_equal(actual,cv2.cvtColor(expected,cv2.COLOR_BGR2RGB))
        view.close_by_user()
        assert not root.show_binary_var.get()
        root.cap_histerese.position=314
        root.ultimo_bin_img=np.full((45,70),125,np.uint8)
        root.show_binary_var.set(True)
        on_binary_visibility_changed(root)
        root.update()
        other=root._binary_viewers[name]
        other._render()
        assert other is not view
        assert other._display_video_index()==313
        assert other.counter_var.get()=='Frame 314 / 1000'
        assert int(other.history[-1][0,0])==125
    finally:
        for v in tuple(getattr(root,'_binary_viewers',{}).values()):v.close()
        root.destroy()
