"""Regression: loading a new video must not silently remove method parameters.

Sidebar methods create Parameter adjustment BEFORE entering the video selector;
a full scientific-session reset must keep that newly selected method's panel.
Plain Import or Reset, by contrast, must discard old method-specific widgets.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
import types

import pytest

if importlib.util.find_spec('customtkinter') is None and 'customtkinter' not in sys.modules:
    ctk = types.ModuleType('customtkinter')
    ctk.__spec__ = importlib.machinery.ModuleSpec('customtkinter', loader=None)
    ctk.CTk = type('CTk', (object,), {})
    ctk.set_appearance_mode = lambda *_: None
    ctk.set_default_color_theme = lambda *_: None
    sys.modules['customtkinter'] = ctk

from dropen3.workflows.media import MediaMixin
from dropen3.workflows import media as media_module


class Panel:
    def __init__(self):
        self.destroyed = False

    def destroy(self):
        self.destroyed = True


class EmptyTable:
    def get_children(self):
        return []


class Host(MediaMixin):
    def __init__(self, old_path):
        self.video_path = str(old_path) if old_path else None
        self.current_mode = 'HIS'
        self.tree = EmptyTable()
        self.ajustes_container = Panel()
        self.cap = self.cap_vel = self.cap_histerese = None
        self.after_id = None
        self.analysis_active = self.vel_active = self.video_playing = False
        self._analysis_has_started = False
        self.cancelled = False
        self.activated = None

    def stop_video(self):
        pass

    def _validate_media_path(self, path, required):
        return True

    def _activate_analysis_source(self, path):
        self.activated = path

    def _sync_media_action_buttons(self):
        pass


@pytest.mark.parametrize('mode', ['HIS', 'DROP', 'SPRAY_IMPACT', 'WCA'])
def test_selected_method_keeps_parameter_adjustment_when_new_media_is_valid(tmp_path, monkeypatch, mode):
    old_video = tmp_path / 'old.mp4'
    new_video = tmp_path / 'new.mp4'
    old_video.write_bytes(b'previous')
    new_video.write_bytes(b'new')
    monkeypatch.setattr(media_module.messagebox, 'askyesno', lambda *a: False)
    monkeypatch.setattr(media_module.filedialog, 'askopenfilename', lambda **k: str(new_video))
    host = Host(old_video)
    host.current_mode = mode
    panel = host.ajustes_container
    def launch():
        path = host.get_or_load_media(is_video=True)
        # The selected method may open additional configuration dialogs and
        # stage pickers before any processing starts: controls must exist now.
        assert host.ajustes_container is panel
        assert not panel.destroyed
        return path
    result = host._run_selected_method(launch)
    assert result == str(new_video)
    assert host.video_path == str(new_video)
    assert host.activated == str(new_video)
    assert host.ajustes_container is panel and not panel.destroyed
    assert host._method_launch_preserves_adjustments is False
    assert not host.analysis_active and not host.vel_active


def test_import_style_replacement_discards_stale_parameter_panel(tmp_path, monkeypatch):
    old_video = tmp_path / 'old.mp4'
    new_video = tmp_path / 'new.mp4'
    old_video.write_bytes(b'previous')
    new_video.write_bytes(b'new')
    monkeypatch.setattr(media_module.messagebox, 'askyesno', lambda *a: False)
    monkeypatch.setattr(media_module.filedialog, 'askopenfilename', lambda **k: str(new_video))
    host = Host(old_video)
    old_panel = host.ajustes_container
    assert host.get_or_load_media(is_video=True) == str(new_video)
    assert old_panel.destroyed
    assert host.ajustes_container is None


def test_cancel_preserves_current_video_and_panel(tmp_path, monkeypatch):
    old_video = tmp_path / 'old.mp4'
    old_video.write_bytes(b'previous')
    monkeypatch.setattr(media_module.messagebox, 'askyesno', lambda *a: False)
    monkeypatch.setattr(media_module.filedialog, 'askopenfilename', lambda **k: '')
    host = Host(old_video)
    panel = host.ajustes_container
    assert host._run_selected_method(lambda: host.get_or_load_media(is_video=True)) is None
    assert host.video_path == str(old_video)
    assert host.ajustes_container is panel and not panel.destroyed
    assert host._method_launch_preserves_adjustments is False


def test_exception_during_method_launch_does_not_leak_preservation_flag(tmp_path):
    old_video = tmp_path / 'old.mp4'
    old_video.write_bytes(b'previous')
    host = Host(old_video)
    def broken():
        raise RuntimeError('simulated selection error')
    with pytest.raises(RuntimeError, match='selection error'):
        host._run_selected_method(broken)
    assert host._method_launch_preserves_adjustments is False
    panel = host.ajustes_container
    host._reset_session_for_new_media()
    assert panel.destroyed and host.ajustes_container is None
