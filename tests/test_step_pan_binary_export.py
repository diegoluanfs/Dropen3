"""Integration contracts for selection stages, zoom panning, frame export and binary preview."""
from types import SimpleNamespace
import struct

import cv2
import numpy as np
import pytest

from dropen3.ui.frame_export import frame_as_dib, _bgr_frame
from dropen3.ui.frame_picker import FramePicker
from dropen3.ui.guidance import FRAME_SELECT, BASE_CONFIRM
from dropen3.ui.stage_protocol import STAGE_PREVIOUS, STAGE_NEXT


@pytest.fixture
def picker_factory(monkeypatch):
    rendered = []
    monkeypatch.setattr(cv2, 'namedWindow', lambda *_: None)
    monkeypatch.setattr(cv2, 'resizeWindow', lambda *_: None)
    monkeypatch.setattr(cv2, 'moveWindow', lambda *_: None)
    monkeypatch.setattr(cv2, 'setMouseCallback', lambda *_: None)
    monkeypatch.setattr(cv2, 'imshow', lambda _name, image: rendered.append(image.copy()))
    monkeypatch.setattr(cv2, 'getWindowProperty', lambda *_: 1)
    monkeypatch.setattr(cv2, 'waitKeyEx', lambda *_: -1)
    owner=SimpleNamespace(winfo_screenwidth=lambda: 1200, winfo_screenheight=lambda: 900)
    def make(stage=0, total=3, instructions=FRAME_SELECT):
        p=FramePicker(owner,'Test Selector',instructions,stage_index=stage,stage_count=total)
        p.set_frame_position(25,100)
        image=np.arange(640*960*3,dtype=np.uint32).reshape((640,960,3)).astype(np.uint8)
        p.show(image)
        return p
    return make, rendered


def press(p, action):
    rect = next(b for b in p.toolbar_buttons if b[0]==action)
    _name,_label,x1,y1,x2,y2=rect
    p._mouse(cv2.EVENT_LBUTTONDOWN,(x1+x2)//2,(y1+y2)//2,0,None)
    p._flush_ui_events()


def test_previous_next_change_stages_not_frames(picker_factory):
    make,_ = picker_factory
    first=make(0,3)
    assert not first._toolbar_enabled('previous')
    assert first._toolbar_enabled('next')
    press(first,'next')
    assert first.wait_key()==STAGE_NEXT
    assert first.frame_index==25
    second=make(1,3,BASE_CONFIRM)
    second.set_stage_ready(False)
    assert second._toolbar_enabled('previous')
    assert not second._toolbar_enabled('next')
    press(second,'next')
    assert second._pending_key is None
    second.set_stage_ready(True)
    press(second,'previous')
    assert second.wait_key()==STAGE_PREVIOUS
    press(second,'next')
    assert second.wait_key()==STAGE_NEXT


def test_zoom_panning_uses_left_drag_without_measurement_click(picker_factory):
    make,_=picker_factory
    p=make()
    measurement=[]
    p.set_callback(lambda *args:measurement.append(args))
    press(p,'zoom_in')
    assert p.zoom > 1
    x,y,w,h=p.transform.display
    center=(x+w//2,p.header+y+h//2)
    initial=p.transform.source
    p._mouse(cv2.EVENT_LBUTTONDOWN,*center,0,None)
    p._mouse(cv2.EVENT_MOUSEMOVE,center[0]-75,center[1]-40,cv2.EVENT_FLAG_LBUTTON,None)
    p._mouse(cv2.EVENT_LBUTTONUP,center[0]-75,center[1]-40,0,None)
    p._flush_ui_events()
    assert p.transform.source!=initial
    assert not measurement
    # A click without drag still selects a measurement point.
    p._mouse(cv2.EVENT_LBUTTONDOWN,*center,0,None)
    p._mouse(cv2.EVENT_LBUTTONUP,*center,0,None)
    p._flush_ui_events()
    assert len(measurement)==1 and measurement[0][0]==cv2.EVENT_LBUTTONDOWN


def test_save_copy_clicks_do_not_touch_science_frame(picker_factory,monkeypatch):
    from dropen3.ui import frame_picker as mod
    make,_=picker_factory
    p=make()
    original=p.frame.copy()
    actions=[]
    monkeypatch.setattr(mod,'save_frame',lambda frame,*args: actions.append(('save',frame.copy())) or 'frame.png')
    monkeypatch.setattr(mod,'copy_frame_to_clipboard',lambda frame: actions.append(('copy',frame.copy())))
    press(p,'save'); press(p,'copy')
    monkeypatch.setattr(cv2,'waitKeyEx',lambda *_:3)
    assert p.wait_key(1)==-1
    assert [name for name,_ in actions]==['save','copy','copy']
    for _,frame in actions:
        np.testing.assert_array_equal(frame,original)


def test_binary_dib_is_native_size_bottom_up_and_padded():
    frame=np.array([[[1,2,3],[4,5,6],[7,8,9]],
                    [[10,11,12],[13,14,15],[16,17,18]]],dtype=np.uint8)
    payload=frame_as_dib(frame)
    size,w,h,planes,bpp,compression,pixel_len,*_=struct.unpack('<IiiHHIIiiII',payload[:40])
    assert (size,w,h,planes,bpp,compression,pixel_len)==(40,3,2,1,24,0,24)
    assert payload[40:49]==frame[1].tobytes()
    assert payload[52:61]==frame[0].tobytes()
    np.testing.assert_array_equal(_bgr_frame(frame),frame)


def test_gray_binary_viewer_has_visible_toolbar_and_history(monkeypatch):
    from dropen3.ui import binary_viewer as mod
    captured=[]
    class FakePicker:
        def __init__(self,owner,name,instructions,**kwargs):
            assert kwargs['show_navigation']
            self.frame=None
            self.keys=[]
            self.index=0
        def set_frame_position(self,i,total):self.index=i;self.total=total
        def set_status(self,s):pass
        def show(self,f):self.frame=f.copy();captured.append(f.copy())
        def wait_key(self,delay):return self.keys.pop(0) if self.keys else -1
        def take_seek(self):return None
    monkeypatch.setattr(mod,'FramePicker',FakePicker)
    owner=SimpleNamespace()
    a=np.array([[0,255],[20,90]],np.uint8)
    b=np.array([[15,75],[20,200]],np.uint8)
    view=mod.BinaryViewer(owner,'Binary',a)
    view.show(a);view.show(b)
    assert len(view.history)==2 and view.index==1
    view.picker.keys.append(ord('a'))
    view.show(b)
    assert view.index==0 and not view.follow_latest
    np.testing.assert_array_equal(view.picker.frame,a)
    np.testing.assert_array_equal(a,[[0,255],[20,90]])


def test_binary_diagnostic_wiring_covers_all_workflows():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]/'dropen3/workflows'
    for name,count in [('hysteresis.py',4),('impact.py',6)]:
        source=(root/name).read_text(encoding='utf-8')
        assert source.count('show_binary_preview(self, window_name,') == count
        assert 'WND_PROP_TOPMOST, 1' not in source


def test_stage_machine_supports_previous_from_baseline_and_roi(monkeypatch):
    from dropen3.ui import stage_selection as mod
    from dropen3.ui.roi_picker import PREVIOUS_STAGE

    opened=[]
    class FakeCap:
        index=0
        def get(self,prop):return 25 if prop==cv2.CAP_PROP_FRAME_COUNT else 0
        def set(self,prop,idx):self.index=int(idx)
        def read(self):return True,np.full((40,60,3),self.index,np.uint8)

    class FakeStagePicker:
        def __init__(self, owner, name, instructions, *, stage_index, stage_count):
            self.stage=stage_index
            self.serial=sum(i==stage_index for i in opened)
            opened.append(stage_index)
            self.cb=None
            self.ready=False
        def set_callback(self,cb):self.cb=cb
        def set_frame_position(self,*args):pass
        def set_stage_ready(self,ready):self.ready=ready
        def set_status(self,text):pass
        def show(self,frame):pass
        def wait_key(self,delay=0):
            if self.stage==0:return STAGE_NEXT
            if self.stage==1 and self.serial==0:return STAGE_PREVIOUS
            if self.stage==1:
                self.cb(cv2.EVENT_LBUTTONDOWN,3,5,0,None)
                self.cb(cv2.EVENT_LBUTTONDOWN,37,5,0,None)
                return STAGE_NEXT
            raise AssertionError('Unexpected stage')
        def close(self):pass

    roi_calls=[]
    def fake_roi(*args,**kwargs):
        roi_calls.append(kwargs)
        return PREVIOUS_STAGE if len(roi_calls)==1 else (5,7,20,19)

    monkeypatch.setattr(mod,'FramePicker',FakeStagePicker)
    monkeypatch.setattr(mod,'select_guided_roi',fake_roi)
    result=mod.select_video_setup(object(),FakeCap(),with_roi=True)
    assert opened==[0,1,0,1,1]
    assert len(roi_calls)==2
    assert result[3]==((3,5),(37,5)) and result[4]==(5,7,20,19)
    assert result[1].shape==(40,60,3)


def test_save_frame_is_exact_png_without_ui(monkeypatch,tmp_path):
    from tkinter import filedialog
    from dropen3.ui.frame_export import save_frame
    target=tmp_path/'frame.png'
    monkeypatch.setattr(filedialog,'asksaveasfilename',lambda **kwargs:str(target))
    source=np.arange(40*50,dtype=np.uint8).reshape((40,50))
    assert save_frame(source,name='Binary: Video')==str(target)
    np.testing.assert_array_equal(cv2.imread(str(target),cv2.IMREAD_GRAYSCALE),source)


def test_zoom_roi_shift_drag_continues_to_measure(picker_factory):
    from dropen3.ui.guidance import ROI
    make,_=picker_factory
    p=make(1,3,ROI)
    p.set_callback(lambda *args: events.append(args),clip_drag=True)
    events=[]
    press(p,'zoom_in')
    dx,dy,w,h=p.transform.display
    x,y=dx+w//2,p.header+dy+h//2
    shift=cv2.EVENT_FLAG_SHIFTKEY|cv2.EVENT_FLAG_LBUTTON
    p._mouse(cv2.EVENT_LBUTTONDOWN,x,y,shift,None)
    p._mouse(cv2.EVENT_MOUSEMOVE,x+25,y+20,shift,None)
    p._mouse(cv2.EVENT_LBUTTONUP,x+25,y+20,cv2.EVENT_FLAG_SHIFTKEY,None)
    p._flush_ui_events()
    assert [e[0] for e in events]==[cv2.EVENT_LBUTTONDOWN,cv2.EVENT_MOUSEMOVE,cv2.EVENT_LBUTTONUP]
