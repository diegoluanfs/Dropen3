"""Regression tests for UI playback colors, binary opt-out and Home-only controls.

The scientific decoder and measurement state must not change when binary
preview is dismissed or when Analysis Home is displayed.
"""
from __future__ import annotations

from types import SimpleNamespace
import tkinter as tk
import ast
from pathlib import Path

import numpy as np

from dropen3.ui.appearance import value
from dropen3.ui.binary_viewer import show_binary_preview
from dropen3.ui.media_home import MediaHomeMixin
from dropen3.ui.tk_binary_viewer import TkBinaryViewer
# Isolate the migrated media callbacks: importing the entire MediaMixin would
# load CustomTkinter and the scientific GUI even for these headless tests.
_media_source = Path(__file__).resolve().parents[1] / 'dropen3/workflows/media.py'
_media_tree = ast.parse(_media_source.read_text(encoding='utf-8'))
_media_class = next(n for n in _media_tree.body if isinstance(n, ast.ClassDef) and n.name == 'MediaMixin')
_media_functions = {}
for _name in ('toggle_video', 'prev_frame', 'next_frame', '_on_frame_key'):
    _method = next(n for n in _media_class.body if isinstance(n, ast.FunctionDef) and n.name == _name)
    _namespace = {}
    from dropen3.ui.navigation import tk_frame_direction
    exec(compile(ast.Module(body=[_method], type_ignores=[]), str(_media_source), 'exec'), {'tk_frame_direction': tk_frame_direction}, _namespace)
    _media_functions[_name] = _namespace[_name]


class FakeButton:
    def __init__(self):
        self.options = {'fg_color': '#123456', 'hover_color': '#234567'}
    def cget(self, key):
        return self.options[key]
    def configure(self, **values):
        self.options.update(values)


class Host(MediaHomeMixin):
    def __init__(self):
        self._init_media_homes()
        self.btn_prev = FakeButton()
        self.btn_play = FakeButton()
        self.btn_next = FakeButton()
        self.btn_start_an = FakeButton()
        self.analysis_active = False
        self.vel_active = False
        self.current_mode = 'HIS'
        self.show_binary_var = tk.BooleanVar(master=tk.Tcl(), value=True)
    def after_cancel(self, _token):
        pass


def test_continue_is_green_like_start(tmp_path):
    host = Host()
    clip = tmp_path / 'sample.mp4'
    clip.write_bytes(b'already validated at selection boundary')
    host._remember_original_media(str(clip))
    assert host.btn_start_an.options['fg_color'] == value('interface', 'analysis_start_color')
    host.analysis_active = True
    host._mark_analysis_started()
    assert host.btn_start_an.options['text'] == 'PAUSE ANALYSIS'
    assert host.btn_start_an.options['fg_color'] == value('interface', 'analysis_pause_color')
    host.analysis_active = False
    host._analysis_paused = True
    host._sync_analysis_play_button()
    assert host.btn_start_an.options['text'] == 'CONTINUE ANALYSIS'
    assert host.btn_start_an.options['fg_color'] == value('interface', 'analysis_start_color')
    assert host.btn_start_an.options['hover_color'] == value('interface', 'analysis_start_hover_color')


def test_original_home_buttons_are_grey_in_analysis_and_restore_on_home(tmp_path):
    host = Host()
    clip = tmp_path / 'sample.mp4'
    clip.write_bytes(b'already validated by selector')
    host._remember_original_media(str(clip))
    for name in ('btn_prev','btn_play','btn_next'):
        button = getattr(host,name)
        assert button.options['state'] == 'normal', name
        assert button.options['fg_color'] != value('interface','media_action_disabled_color')
    host._active_media_view = 'analysis'
    host._sync_media_action_buttons()
    for name in ('btn_prev','btn_play','btn_next'):
        button = getattr(host,name)
        assert button.options['state'] == 'disabled', name
        assert button.options['fg_color'] == value('interface','media_action_disabled_color'), name
        assert button.options['hover_color'] == value('interface','media_action_disabled_color'), name
    # The scientific analysis button is separate and stays available.
    assert host.btn_start_an.options['state'] == 'normal'
    host._active_media_view = 'original'
    host._sync_media_action_buttons()
    for name in ('btn_prev','btn_play','btn_next'):
        assert getattr(host,name).options['state'] == 'normal'


def test_binary_x_updates_checkbox_but_internal_close_does_not(monkeypatch):
    flag = tk.BooleanVar(master=tk.Tcl(), value=True)
    closed = []
    owner = SimpleNamespace(show_binary_var=flag, _binary_viewers={})
    class FakeWindow:
        def destroy(self): closed.append(True)
    def viewer():
        instance = TkBinaryViewer.__new__(TkBinaryViewer)
        instance.owner = owner
        instance.name = 'Binary Video WLS'
        instance.closed = False
        instance._pending_render = None
        instance.window = FakeWindow()
        instance.history = []
        instance.frame_ids = []
        instance._photo = None
        owner._binary_viewers[instance.name] = instance
        return instance
    first = viewer()
    first.close()  # app reset and internal shutdown preserve preference
    assert flag.get() is True and owner._binary_viewers == {}
    second = viewer()
    second.close_by_user()  # WM_DELETE_WINDOW callback
    assert flag.get() is False and second.closed and owner._binary_viewers == {}
    assert len(closed) == 2


def test_binary_dispatch_remains_closed_until_checkbox_is_checked(monkeypatch):
    from dropen3.ui import tk_binary_viewer
    opens = []
    class Viewer:
        def __init__(self, owner, name, frame):
            self.name = name
            self.frames = []
            opens.append(self)
        def is_open(self): return True
        def show(self, frame): self.frames.append(frame.copy())
        def set_frame_index(self, index): pass
    monkeypatch.setattr(tk_binary_viewer, 'TkBinaryViewer', Viewer)
    flag = tk.BooleanVar(master=tk.Tcl(), value=False)
    owner = SimpleNamespace(show_binary_var=flag, _binary_viewers={})
    data = np.zeros((12, 15), dtype=np.uint8)
    show_binary_preview(owner, 'Binary Video Impact WLS', data)
    assert opens == [] and owner._binary_viewers == {}
    flag.set(True)
    show_binary_preview(owner, 'Binary Video Impact WLS', data)
    assert len(opens) == 1 and len(opens[0].frames) == 1


def test_analysis_home_methods_are_noops_even_when_invoked_directly():
    calls = []
    host = SimpleNamespace(
        _active_media_view='analysis',
        _toggle_original_playback=lambda: calls.append('toggle'),
        _step_original_frame=lambda amount: calls.append(amount),
        _step_preview=lambda amount: calls.append(('analysis',amount)),
        _preview_navigation_allowed=lambda: True,
        video_playing=False,
    )
    _media_functions['toggle_video'](host)
    _media_functions['prev_frame'](host)
    _media_functions['next_frame'](host)
    assert calls == []
    host._active_media_view = 'original'
    _media_functions['toggle_video'](host)
    _media_functions['prev_frame'](host)
    _media_functions['next_frame'](host)
    assert calls == ['toggle', -1, 1]


def test_home_navigation_shortcuts_do_not_move_analysis_frames():
    event = SimpleNamespace(widget=SimpleNamespace(winfo_class=lambda: 'Canvas'), keysym='d')
    calls=[]
    host=SimpleNamespace(_active_media_view='analysis',
                         _preview_navigation_allowed=lambda: True,
                         _step_original_frame=lambda d: calls.append(d))
    assert _media_functions['_on_frame_key'](host, event) is None
    assert calls == []
    host._active_media_view='original'
    assert _media_functions['_on_frame_key'](host,event) == 'break'
    assert calls == [1]


def test_real_binary_x_close_stays_closed_until_user_enables_checkbox_again():
    """Exercise the native Tk window protocol (requires graphical display)."""
    try:
        root = tk.Tk()
    except tk.TclError:
        import pytest
        pytest.skip('No graphical display')
    try:
        root.geometry('540x420+25+25')
        root.show_binary_var = tk.BooleanVar(master=root, value=True)
        frame = np.zeros((32, 48), dtype=np.uint8)
        name = 'Binary Video WLS'
        show_binary_preview(root, name, frame)
        root.update()
        view = root._binary_viewers[name]
        assert view.window.protocol('WM_DELETE_WINDOW')
        assert view.is_open() and root.show_binary_var.get()
        # Equivalent to clicking the X: invokes the registered callback.
        view.close_by_user()
        root.update()
        assert root.show_binary_var.get() is False
        assert not view.is_open() and not root._binary_viewers
        show_binary_preview(root, name, frame)
        root.update()
        assert not root._binary_viewers
        root.show_binary_var.set(True)  # User checks Show Binary Video again.
        show_binary_preview(root, name, frame)
        root.update()
        assert root._binary_viewers[name].is_open()
        root._binary_viewers[name].close()  # Internal close retains preference.
        assert root.show_binary_var.get() is True
    finally:
        root.destroy()


def test_switching_home_context_immediately_refreshes_playback_button_state(tmp_path):
    clip = tmp_path / 'valid.mp4'
    clip.write_bytes(b'already validated at import')
    host = Host()
    host._remember_original_media(str(clip))

    class LayoutPiece:
        def place(self, **_kwargs): pass
        def pack(self, **_kwargs): pass
        def pack_forget(self): pass
        def configure(self, **_kwargs): pass

    class FloatVar:
        def __init__(self): self.value = 0.5
        def set(self, v): self.value = v
        def get(self): return self.value

    host.pan_x_var = FloatVar()
    host.pan_y_var = FloatVar()
    host.table_container = LayoutPiece()
    host.slider_pan_lateral = LayoutPiece()
    host.slider_pan_inferior = LayoutPiece()
    host.canvas_view = LayoutPiece()
    host._save_home_settings = lambda: None
    host._stop_original_playback = lambda: None
    host._sync_frame_controls = lambda: None
    host._sync_home_play_button = lambda: None
    host._switch_home_context('analysis')
    assert host._active_media_view == 'analysis'
    assert all(getattr(host, name).options['state'] == 'disabled'
               for name in ('btn_prev', 'btn_play', 'btn_next'))
    host._switch_home_context('original')
    assert host._active_media_view == 'original'
    assert all(getattr(host, name).options['state'] == 'normal'
               for name in ('btn_prev', 'btn_play', 'btn_next'))
