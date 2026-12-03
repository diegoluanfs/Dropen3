"""Reset must not implicitly opt back into the binary video preview."""
from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from dropen3.ui.binary_viewer import on_binary_visibility_changed, show_binary_preview
from dropen3.ui.media_home import MediaHomeMixin


class BooleanFlag:
    def __init__(self, enabled):
        self.value = enabled
        self.events = []

    def get(self):
        return self.value

    def set(self, value):
        self.events.append(bool(value))
        self.value = bool(value)


class Host(MediaHomeMixin):
    def __init__(self, enabled):
        self._init_media_homes()
        self.show_binary_var = BooleanFlag(enabled)
        self._binary_viewers = {}
        self.show_edges = False
        self._close_capture_calls = 0

    def _close_original_media(self):
        pass

    def _close_binary_inspection_capture(self):
        self._close_capture_calls += 1

    def _sync_edge_detection_button(self):
        pass

    def _sync_media_action_buttons(self):
        pass


@pytest.mark.parametrize('initially_enabled', [True, False])
def test_reset_unchecks_preview_closes_window_and_forbids_stale_callback(monkeypatch, initially_enabled):
    from dropen3.ui import tk_binary_viewer

    masks = []

    class Viewer:
        def __init__(self, owner, name, frame):
            self.owner = owner
            self.name = name
            self.closed = False
            self.last_mask = frame.copy()
            masks.append(('created', name))

        def is_open(self):
            return not self.closed

        def show(self, frame):
            self.last_mask = frame.copy()

        def close(self):
            # Simulate a queued redraw during destruction. It must not reopen.
            assert self.owner.show_binary_var.get() is False
            self.closed = True
            self.owner._binary_viewers.pop(self.name, None)
            show_binary_preview(self.owner, self.name, self.last_mask)
            masks.append(('closed', self.name))

    monkeypatch.setattr(tk_binary_viewer, 'TkBinaryViewer', Viewer)
    owner = Host(initially_enabled)
    stale_mask = np.full((8, 12), 255, dtype=np.uint8)
    owner.ultimo_bin_img = stale_mask.copy()
    owner._binary_last_preview_name = 'Binary WLS'
    owner._binary_inspection_frame_index = 8
    owner._binary_viewers['Binary WLS'] = Viewer(owner, 'Binary WLS', stale_mask)

    owner._reset_media_homes()

    assert owner.show_binary_var.get() is False
    assert owner.show_binary_var.events[-1] is False
    assert 'ultimo_bin_img' not in vars(owner)
    assert owner._binary_last_preview_name is None
    assert owner._binary_viewers == {}
    assert masks == [('created', 'Binary WLS'), ('closed', 'Binary WLS')]
    assert owner._close_capture_calls >= 1

    # Old scheduled video callback cannot recreate the window after Reset.
    show_binary_preview(owner, 'Binary WLS', stale_mask)
    on_binary_visibility_changed(owner)
    assert owner._binary_viewers == {}
    assert len(masks) == 2

    # A deliberate user opt-in during a new analysis is still supported.
    owner.show_binary_var.set(True)
    on_binary_visibility_changed(owner)
    assert owner._binary_viewers == {}  # No stale mask/name is remembered.
    owner.ultimo_bin_img = np.full((8, 12), 42, dtype=np.uint8)
    show_binary_preview(owner, 'New Binary', owner.ultimo_bin_img)
    assert list(owner._binary_viewers) == ['New Binary']
    owner.show_binary_var.set(False)
    owner._binary_viewers['New Binary'].close()


def test_both_reset_buttons_share_reset_media_homes_path():
    source = (Path(__file__).resolve().parents[1] / 'dropen3/ui/actions.py').read_text(encoding='utf-8')
    klass = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == 'ActionsMixin')
    for method in ('reset_analysis', 'reset_all'):
        fn = next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == method)
        assert 'self._reset_media_homes()' in ast.unparse(fn), method
