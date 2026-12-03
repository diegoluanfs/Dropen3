"""Regression tests for the unified analysis button and synchronized binary review.

The scientific decoder cursor must remain independent of read-only historical
inspection. Resuming uses the existing scheduled processing callback chain.
"""
from __future__ import annotations

from collections import deque
from pathlib import Path
from types import SimpleNamespace
import tkinter as tk

import cv2
import numpy as np
import pytest

import ast
from dropen3.workflows.media_types import media_kind, required_media_kind
from dropen3.ui.appearance import value
from dropen3.ui.binary_viewer import show_binary_preview
from dropen3.ui.media_home import MediaHomeMixin
from dropen3.ui.tk_binary_viewer import TkBinaryViewer


class Widget:
    def __init__(self):
        self.data = {'fg_color':'#123456','hover_color':'#234567',
                     'button_color':'#123456','button_hover_color':'#234567','progress_color':'#123456'}
    def configure(self, **kw): self.data.update(kw)
    def cget(self, key): return self.data[key]


class UIHost(MediaHomeMixin):
    def __init__(self):
        self._init_media_homes()
        self.btn_start_an = Widget()
        self.analysis_active = False
        self.vel_active = False
        self.current_mode = 'HIS'
    def after_cancel(self, *_): pass


def test_one_button_starts_green_runs_red_and_continues_blue(tmp_path):
    host = UIHost()
    host._sync_media_action_buttons()
    assert host.btn_start_an.data['state'] == 'disabled'
    assert host.btn_start_an.data['fg_color'] == value('interface','media_action_disabled_color')
    media = tmp_path / 'video.mp4';media.write_bytes(b'media validated by file picker')
    host._remember_original_media(str(media))
    assert host.btn_start_an.data['state'] == 'normal'
    assert host.btn_start_an.data['text'] == 'START ANALYSIS'
    assert host.btn_start_an.data['fg_color'] == value('interface','analysis_start_color')
    host.analysis_active = True
    host._mark_analysis_started()
    assert host.btn_start_an.data['text'] == 'PAUSE ANALYSIS'
    assert host.btn_start_an.data['fg_color'] == value('interface','analysis_pause_color')
    host.analysis_active = False; host.vel_active = False
    host._analysis_paused = True
    host._sync_analysis_play_button()
    assert host.btn_start_an.data['text'] == 'CONTINUE ANALYSIS'
    assert host.btn_start_an.data['fg_color'] == value('interface','analysis_continue_color')
    host.analysis_active = True;host._analysis_paused = False
    host._sync_analysis_play_button()
    assert host.btn_start_an.data['text'] == 'PAUSE ANALYSIS'
    host.analysis_active = False
    host._sync_analysis_play_button()
    assert host.btn_start_an.data['text'] == 'START ANALYSIS'
    host._reset_media_homes()
    assert host.btn_start_an.data['state'] == 'disabled'


def test_layout_has_one_analysis_control_and_no_pause_button():
    source = (Path(__file__).resolve().parents[1]/'dropen3/ui/layout.py').read_text(encoding='utf-8')
    assert 'self.btn_pause_an =' not in source
    assert 'command=self.toggle_analysis' in source
    assert 'self.btn_start_an =' in source


def _isolated_actions():
    source = (Path(__file__).resolve().parents[1]/'dropen3/ui/actions.py').read_text(encoding='utf-8')
    tree = ast.parse(source)
    cls = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name=='ActionsMixin')
    methods = [x for x in cls.body if isinstance(x, ast.FunctionDef)
               and x.name in ('toggle_analysis','pause_analysis','start_analysis')]
    mini = ast.ClassDef(name='ActionsForTest', bases=[], keywords=[],
                        body=methods, decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=[mini],type_ignores=[]))
    env = {'messagebox':SimpleNamespace(showwarning=lambda *args: None),
           'required_media_kind':required_media_kind, 'media_kind':media_kind}
    exec(compile(module, 'dropen3/ui/actions.py','exec'), env)
    return env['ActionsForTest']


def test_toggle_pause_then_continue_uses_same_callback_chain(tmp_path):
    ActionsForTest = _isolated_actions()
    class Host(UIHost, ActionsForTest):
        def __init__(self):
            super().__init__()
            self.lbl_status=Widget()
            self.current_mode='HIS'
            self.ultimo_metodo_selecionado='WCA_WLS_DINAMICO'
            self.video_path=None
            self.img_result_original=np.zeros((4,5,3),dtype=np.uint8)
            self.dispatch_count=0
            self._restore_calls=0
        def processar_proximo_frame_wls(self): self.dispatch_count+=1
        def _restore_binary_live_preview(self): self._restore_calls+=1
    host=Host()
    path=tmp_path/'sample.mp4';path.write_bytes(b'good media')
    host.video_path=str(path)
    host._remember_original_media(str(path))
    host._analysis_has_started=True
    host.analysis_active=True
    ActionsForTest.toggle_analysis(host)  # pause running analysis
    assert host._analysis_paused and not host.analysis_active
    assert host.btn_start_an.data['text']=='CONTINUE ANALYSIS'
    ActionsForTest.toggle_analysis(host)  # continue from existing callback chain
    assert host.analysis_active and not host._analysis_paused
    assert host.dispatch_count==0
    assert host._restore_calls==1
    assert host.btn_start_an.data['text']=='PAUSE ANALYSIS'
    # The scheduler's existing tick is the single producer of the next frame.
    host.processar_proximo_frame_wls()
    assert host.dispatch_count==1


def test_binary_dispatch_attaches_decoder_frame_numbers(monkeypatch):
    from dropen3.ui import tk_binary_viewer
    class Viewer:
        def __init__(self, owner, name, first): self.ids=[];self.frames=[]
        def is_open(self): return True
        def set_frame_index(self, frame_id): self.ids.append(frame_id)
        def show(self, frame): self.frames.append(frame.copy())
    monkeypatch.setattr(tk_binary_viewer,'TkBinaryViewer',Viewer)
    class Capture:
        def __init__(self, pos): self.pos=pos
        def get(self, code):
            if code == cv2.CAP_PROP_POS_FRAMES:
                return self.pos
            if code == cv2.CAP_PROP_FRAME_COUNT:
                return 450
            raise AssertionError(f'Unexpected property {code}')
    owner=SimpleNamespace(current_mode='HIS',cap_histerese=Capture(71), _binary_viewers={})
    mask=np.ones((8,9),dtype=np.uint8)
    pristine=mask.copy()
    show_binary_preview(owner,'Binary Video WLS',mask)
    viewer=owner._binary_viewers['Binary Video WLS']
    assert viewer.ids==[71]
    assert owner._analysis_processed_frame_index==70
    np.testing.assert_array_equal(mask,pristine)


def test_binary_history_selection_requests_matching_frame_without_rewinding_capture():
    class Viewer:
        history = deque([1,2,3,4,5])
        frame_ids=deque([11,12,15,20,21])
        index=4
        follow_latest=True
        def __init__(self):
            self.seeks=[];self.restores=0;self.rendered=0
            self.owner=SimpleNamespace(_inspect_binary_frame=self.seeks.append,
                                       _restore_binary_live_preview=self.restore)
        def restore(self): self.restores+=1
        def is_open(self): return True
        def _schedule_render(self): self.rendered+=1
    v=Viewer()
    TkBinaryViewer._select_index(v,2)
    assert v.seeks==[15] and v.index==2 and not v.follow_latest
    TkBinaryViewer._select_index(v,4)
    assert v.restores==1 and v.follow_latest
    assert v.rendered==2


def test_source_inspection_keeps_scientific_capture_and_data_unchanged(monkeypatch,tmp_path):
    from dropen3.ui import media_home
    file=tmp_path/'sample.mp4';file.write_bytes(b'validated file')
    frame=np.full((12,18,3),69,dtype=np.uint8)
    science=SimpleNamespace(cursor=25)
    class Capture:
        def __init__(self): self.position=None;self.closed=False
        def isOpened(self):return not self.closed
        def set(self,what,position): assert what==cv2.CAP_PROP_POS_FRAMES;self.position=position
        def read(self): return True,frame.copy()
        def release(self): self.closed=True
    c=Capture()
    monkeypatch.setattr(media_home.cv2,'VideoCapture', lambda path: c)
    class Host(UIHost):
        def __init__(self):
            super().__init__()
            self._original_path=str(file)
            self.canvas_view=object(); self.table_container=object()
            self.lbl_status=Widget()
            self.processing_capture=science
            self.displayed=[]
            self.switches=[]
            self.after_cancelled=[]
        def _stop_original_playback(self): pass
        def _switch_home_context(self, view): self.switches.append(view)
        def _present_home_frame(self, frame): self.displayed.append(frame.copy())
        def _sync_frame_controls(self):pass
        def pause_analysis(self):
            self.analysis_active=False;self.vel_active=False;self._analysis_paused=True
    app=Host()
    app.analysis_active=True;app.vel_active=True
    assert app._inspect_binary_frame(14)
    assert not app.analysis_active and app._analysis_paused
    assert c.position==13 and app._binary_inspection_frame_index==13
    assert app.switches==['analysis']
    np.testing.assert_array_equal(app.displayed[0],frame)
    assert science.cursor==25
    app._close_binary_inspection_capture()
    assert c.closed


def test_go_live_restores_last_scientific_frame_without_seeking():
    class Viewer:
        def __init__(self):
            self.history=deque([np.zeros((2,2)),np.ones((2,2))]);self.index=0
            self.follow_latest=False;self.renders=0
        def is_open(self):return True
        def _schedule_render(self):self.renders+=1
    host=UIHost();viewer=Viewer();host._binary_viewers={'binary':viewer}
    host._active_media_view='analysis'
    host._binary_inspection_frame_index=1
    host._analysis_latest_frame=np.full((4,5,3),34,dtype=np.uint8)
    shown=[];host._present_home_frame=lambda frame:shown.append(frame.copy())
    host._restore_binary_live_preview()
    assert host._binary_inspection_frame_index is None
    assert viewer.follow_latest and viewer.index==1 and viewer.renders==1
    np.testing.assert_array_equal(shown[0],host._analysis_latest_frame)


def test_same_frame_id_does_not_add_duplicate_binary_mask_during_pause():
    view=TkBinaryViewer.__new__(TkBinaryViewer)
    view.closed=False
    view.is_open=lambda:True
    view.history=deque(maxlen=6)
    view.frame_ids=deque(maxlen=6)
    view.index=0
    view.follow_latest=True
    view.last_frame_object=None
    view._schedule_render=lambda:None
    image=np.ones((15,20),np.uint8)
    view.set_frame_index(12)
    view.show(image)
    assert len(view.history)==1 and view.frame_ids[-1]==12
    view.show(image.copy())  # pause polling returns another image object
    assert len(view.history)==1
    image[0,0]=9
    view.set_frame_index(13)
    view.show(image)  # same array object, but a *new* scientific frame
    assert len(view.history)==2 and list(view.frame_ids)==[12,13]


def test_unreadable_history_frame_returns_binary_preview_to_live():
    class Viewer:
        def __init__(self):
            self.history=deque([1,2,3]); self.frame_ids=deque([10,11,12])
            self.index=2; self.follow_latest=True;self.render_count=0
            self.restored=[]
            self.owner=SimpleNamespace(_inspect_binary_frame=lambda frame_id:False,
                                       _restore_binary_live_preview=lambda:self.restored.append(True))
        def is_open(self):return True
        def _schedule_render(self):self.render_count+=1
    view=Viewer()
    TkBinaryViewer._select_index(view,0)
    assert view.follow_latest and view.index==2 and view.restored==[True]
    assert view.render_count==1
