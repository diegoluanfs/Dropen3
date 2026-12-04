"""Analysis-only controls become available only after a method starts."""
from __future__ import annotations

import ast
from pathlib import Path

import cv2
import numpy as np

from dropen3.ui.appearance import value
from dropen3.ui.media_home import MediaHomeMixin

ROOT = Path(__file__).resolve().parents[1]


class DummyButton:
    def __init__(self):
        self.options = {}
        self.calls = []

    def configure(self, **kwargs):
        self.options.update(kwargs)
        self.calls.append(kwargs)


class DummyPopup:
    def __init__(self):
        self.open = True

    def winfo_exists(self):
        return self.open

    def destroy(self):
        self.open = False


class MediaHost(MediaHomeMixin):
    def __init__(self):
        self._init_media_homes()
        self.show_edges = False
        self.video_path = None
        self.btn_analysis_home = DummyButton()
        self.btn_analyze = DummyButton()
        self.btn_data_table = DummyButton()
        self.btn_save_data = DummyButton()

    @property
    def buttons(self):
        return (self.btn_analysis_home, self.btn_analyze, self.btn_data_table, self.btn_save_data)


def assert_disabled(host):
    for btn in host.buttons:
        assert btn.options['state'] == 'disabled'
        assert btn.options['fg_color'] == value('interface', 'media_action_disabled_color')
        assert btn.options['hover_color'] == value('interface', 'media_action_disabled_color')


def assert_preanalysis(host):
    disabled = value('interface', 'media_action_disabled_color')
    for btn in host.buttons:
        if btn is host.btn_analyze:
            assert btn.options['state'] == 'normal'
            assert btn.options['fg_color'] != disabled
        else:
            assert btn.options['state'] == 'disabled'
            assert btn.options['fg_color'] == disabled
            assert btn.options['hover_color'] == disabled


def assert_enabled(host):
    for btn in host.buttons:
        assert btn.options['state'] == 'normal'
        assert btn.options['fg_color'] != value('interface', 'media_action_disabled_color')


def test_initial_state_and_invalid_or_cancelled_media_are_disabled(tmp_path):
    host = MediaHost()
    host._sync_media_action_buttons()
    assert_disabled(host)
    host.video_path = str(tmp_path / 'missing.mp4')
    assert not host._has_loaded_media()
    host._sync_media_action_buttons()
    assert_disabled(host)
    # Picking a method does not enable controls; it must select a real media file.
    host.current_mode = 'HIS'
    host._sync_media_action_buttons()
    assert_disabled(host)
    assert host._remember_original_media(None) is False
    assert_disabled(host)


def test_import_or_method_selection_does_not_unlock_analysis_controls(tmp_path):
    path = tmp_path / 'frame.png'
    assert cv2.imwrite(str(path), np.full((20, 30, 3), 90, dtype=np.uint8))
    host = MediaHost()
    host._sync_media_action_buttons()
    assert_disabled(host)
    host._remember_original_media(str(path))  # Import accepts a static image too.
    assert_preanalysis(host)
    host._sync_media_action_buttons()
    assert_preanalysis(host)
    # Reusing the current path through a method must keep controls pending.
    host._activate_analysis_source(str(path))
    assert_preanalysis(host)
    assert host._active_media_view == 'analysis'
    host._remember_original_media(str(path))
    assert_preanalysis(host)
    # Only the selected view changes, not the availability of analysis actions.
    host._active_media_view = 'original'
    host._sync_media_action_buttons()
    assert_preanalysis(host)
    assert host._mark_analysis_started()
    assert_enabled(host)
    host._active_media_view = 'analysis'
    host._sync_media_action_buttons()
    assert_enabled(host)


def test_video_selection_and_reset_disable_actions_again(tmp_path):
    path = tmp_path / 'clip.mp4'
    # The media gate checks that an already accepted file exists and is known.
    path.write_bytes(b'already validated by selection function')
    host = MediaHost()
    host._activate_analysis_source(str(path))
    assert_preanalysis(host)
    host._mark_analysis_started()
    assert_enabled(host)
    host.option_win = DummyPopup()
    host._sync_media_action_buttons()
    assert host.btn_analyze.options['fg_color'] == value('interface', 'analyze_on_color')
    host._reset_media_homes()
    assert not host.option_win.open
    assert_disabled(host)
    assert not host._has_loaded_media()
    # Stale legacy media state cannot re-enable controls after reset.
    host.video_path = str(path)
    host._sync_media_action_buttons()
    assert_disabled(host)
    host._remember_original_media(str(path))
    assert_preanalysis(host)


def test_replaced_or_removed_path_is_not_treated_as_loaded(tmp_path):
    path = tmp_path / 'video.avi'
    path.write_bytes(b'validated externally')
    host = MediaHost()
    host._remember_original_media(str(path))
    assert_preanalysis(host)
    host._mark_analysis_started()
    assert_enabled(host)
    path.unlink()
    host._sync_media_action_buttons()
    assert_disabled(host)


def test_layout_constructs_four_persistent_disabled_buttons_and_calls_sync():
    path = ROOT / 'dropen3/ui/layout.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    klass = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'LayoutMixin')
    method = next(node for node in klass.body if isinstance(node, ast.FunctionDef) and node.name == 'setup_ui')
    code = ast.unparse(method)
    for attribute in ('btn_analysis_home', 'btn_analyze', 'btn_data_table', 'btn_save_data'):
        assert f'self.{attribute} = ui_button' in code
    assert code.count("state='disabled'") >= 4
    assert 'self._sync_media_action_buttons()' in code
