"""A new video must invalidate all previous binary and scientific session state."""
from types import SimpleNamespace
import importlib.util
import importlib.machinery
import sys
import types

if importlib.util.find_spec("customtkinter") is None and "customtkinter" not in sys.modules:
    ctk = types.ModuleType("customtkinter")
    ctk.__spec__ = importlib.machinery.ModuleSpec("customtkinter", loader=None)
    ctk.CTk = type("CTk", (object,), {})
    ctk.set_appearance_mode = lambda *_: None
    ctk.set_default_color_theme = lambda *_: None
    sys.modules["customtkinter"] = ctk
from pathlib import Path

import cv2
import numpy as np
import pytest

from dropen3.ui import binary_viewer
from dropen3.workflows.media import MediaMixin
from dropen3.workflows import media as media_module
from dropen3.workflows.wls_runtime import (
    cancel_workflow_scheduled_frames,
    schedule_workflow_frame,
)


class FakeViewer:
    created = []

    def __init__(self, owner, name, frame):
        self.owner = owner
        self.name = name
        self.closed = False
        self.images = []
        FakeViewer.created.append(self)

    def close(self):
        self.closed = True
        self.owner._binary_viewers.pop(self.name, None)

    def is_open(self):
        return not self.closed

    def show(self, image):
        self.images.append(image.copy())


def test_hysteresis_never_leaves_two_binary_windows_alive(monkeypatch):
    from dropen3.ui import tk_binary_viewer
    FakeViewer.created.clear()
    monkeypatch.setattr(tk_binary_viewer, 'TkBinaryViewer', FakeViewer)
    owner = SimpleNamespace(_binary_viewers={})
    frame = np.ones((12, 15), np.uint8)
    binary_viewer.show_binary_preview(owner, 'Binary Video WLS', frame)
    binary_viewer.show_binary_preview(owner, 'Binary Video WLS', frame)
    assert len(FakeViewer.created) == 1
    binary_viewer.show_binary_preview(owner, 'Binary Video WLS (Another Method)', frame)
    assert FakeViewer.created[0].closed
    assert len(owner._binary_viewers) == 1
    assert len([v for v in FakeViewer.created if not v.closed]) == 1
    assert 'Binary Video WLS (Another Method)' in owner._binary_viewers


class Capture:
    def __init__(self):
        self.released = 0
    def release(self):
        self.released += 1


class FakeTable:
    def __init__(self, initial):
        self.rows = list(initial)
    def get_children(self):
        return list(self.rows)
    def delete(self, row):
        self.rows.remove(row)


class FakeValue:
    def __init__(self, value):
        self.value = value
    def get(self):
        return self.value
    def set(self, value):
        self.value = value


class Host(MediaMixin):
    def __init__(self, previous):
        self.video_path = str(previous)
        self.cap = Capture()
        self.cap_histerese = Capture()
        self.cap_vel = Capture()
        self.previous_captures = (self.cap, self.cap_histerese, self.cap_vel)
        self.after_id = 'playback-1'
        self._wls_after_id = 'wls-1'
        self._workflow_after_ids = {'impact-1'}
        self._workflow_schedule_epoch = 0
        self.cancelled = []
        self.tree = FakeTable(['old-primary'])
        self.tree_secondary = FakeTable(['old-secondary'])
        self.show_binary_var = FakeValue(True)
        self._binary_viewers = {}
        self._binary_last_preview_name = 'Binary Video WLS'
        self.ultimo_bin_img = np.full((5, 8), 200, np.uint8)
        self._analysis_has_started = True
        self.analysis_active = True
        self.vel_active = True
        self.video_playing = True
        self._analysis_processed_frame_index = 53
        self.current_frame_idx = 53
        self.total_frames = 400
        self.histerese_background = np.ones((4, 4), np.uint8)
        self.histerese_roi = (2, 3, 10, 10)
        self.p_esq_inicial = (10, 4)
        self.vel_data = {'tempos': [1]}
        self.data = {'history_pos': [2]}
        self.wls_historico = [{'frame': 53}]
        self.ajustes_container = None
        self.img_result_original = None

    def after_cancel(self, item):
        self.cancelled.append(item)

    def stop_video(self):
        self.video_playing = False

    def _activate_analysis_source(self, path):
        self.activated = path

    def _validate_media_path(self, path, required):
        return True


def test_confirm_another_video_fully_resets_previous_session(tmp_path, monkeypatch):
    old, new = tmp_path/'old.mp4', tmp_path/'new.mp4'
    old.write_bytes(b'old'); new.write_bytes(b'new')
    monkeypatch.setattr(media_module.messagebox, 'askyesno', lambda *args: False)
    monkeypatch.setattr(media_module.filedialog, 'askopenfilename', lambda **kwargs: str(new))
    host=Host(old)
    path=host.get_or_load_media(is_video=True)
    assert path == str(new) and host.video_path == str(new)
    assert host.activated == str(new)
    assert {'wls-1','impact-1','playback-1'} <= set(host.cancelled)
    assert all(cap.released==1 for cap in host.previous_captures)
    assert not host.tree.rows and not host.tree_secondary.rows
    assert not host.wls_historico
    assert host.vel_data['tempos']==[] and host.data=={}
    assert host.show_binary_var.get() is False
    assert not hasattr(host, 'ultimo_bin_img')
    assert host._binary_last_preview_name is None
    assert host._analysis_processed_frame_index is None
    assert host.current_frame_idx==0 and host.total_frames==0
    assert host.histerese_background is None and host.histerese_roi is None
    assert host._workflow_schedule_epoch==1
    assert not host.analysis_active and not host.vel_active


@pytest.mark.parametrize('selection', ['', 'invalid.mp4'])
def test_cancel_or_invalid_media_preserves_existing_session(tmp_path,monkeypatch,selection):
    old=tmp_path/'old.mp4';old.write_bytes(b'old')
    monkeypatch.setattr(media_module.messagebox, 'askyesno', lambda *args: False)
    monkeypatch.setattr(media_module.filedialog, 'askopenfilename',lambda **kwargs: selection)
    host=Host(old)
    if selection:
        host._validate_media_path=lambda *_: False
    assert host.get_or_load_media(is_video=True) is None
    assert host.video_path==str(old)
    assert host.analysis_active and host.show_binary_var.get()
    assert host.tree.rows==['old-primary'] and host.wls_historico
    assert all(not c.released for c in host.previous_captures)
    assert host.cancelled==[]


def test_obsolete_impact_tick_does_not_run_after_media_switch():
    events = {}
    scheduled = []
    host=SimpleNamespace(_workflow_after_ids=set(),_workflow_schedule_epoch=0)
    def after(delay, fn):
        key=f'e{len(events)}';events[key]=fn;scheduled.append(key);return key
    host.after=after
    host.after_cancel=lambda key: None  # Simulate callback already in Tk queue.
    fired=[]
    schedule_workflow_frame(host,20,lambda:fired.append('old'))
    cancel_workflow_scheduled_frames(host)
    events[scheduled[0]]()
    assert fired==[]
    schedule_workflow_frame(host,20,lambda:fired.append('new'))
    events[scheduled[1]]()
    assert fired==['new']


def test_real_tk_hysteresis_previews_cannot_coexist():
    """Two different binary titles must still produce only one Tk window."""
    import tkinter as tk
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip('Graphical display unavailable')
    try:
        root.geometry('680x490+70+80')
        root.update()
        img = np.zeros((40, 65), np.uint8)
        binary_viewer.show_binary_preview(root, 'Binary Video WLS', img)
        root.update()
        first = root._binary_viewers['Binary Video WLS']
        binary_viewer.show_binary_preview(root, 'Binary Video Second Method', img)
        root.update()
        assert first.closed
        assert len([child for child in root.winfo_children() if isinstance(child, tk.Toplevel)]) == 1
        assert len(root._binary_viewers) == 1
    finally:
        binary_viewer.close_all_binary_previews(root)
        root.destroy()


@pytest.mark.parametrize('entry', ['run_histerese_wls','run_histerese_wls_primeiro_frame'])
def test_hysteresis_cancel_does_not_erase_current_results(entry):
    from dropen3.workflows.hysteresis import HysteresisMixin
    app = SimpleNamespace(
        get_or_load_media=lambda **kwargs: None,
        tree=FakeTable(['measurement']),
        ultimo_metodo_selecionado='OLD',
        threshold_histerese=71,
        usar_primeiro_frame_como_gota=False,
    )
    assert getattr(HysteresisMixin, entry)(app) is None
    assert app.tree.rows == ['measurement']
    assert app.ultimo_metodo_selecionado == 'OLD'
    assert app.threshold_histerese == 71
    assert app.usar_primeiro_frame_como_gota is False
