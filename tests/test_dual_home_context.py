"""Regression checks for two independently navigable media contexts."""
from __future__ import annotations

import ast
from pathlib import Path

import cv2
import numpy as np

from dropen3.ui.media_home import MediaHomeMixin


class DummyWidget:
    def __init__(self):
        self.last = {}
        self.image = None
    def configure(self, **values):
        self.last.update(values)
    def pack_forget(self):
        pass
    def pack(self, **kwargs):
        pass
    def place(self, **kwargs):
        pass


class FakeVar:
    def __init__(self, value=0.5):
        self.value = value
    def get(self):
        return self.value
    def set(self, value):
        self.value = value


class DualView(MediaHomeMixin):
    def __init__(self):
        self._init_media_homes()
        self.video_path = None
        self.cap = None
        self.total_frames = 0
        self.current_frame_idx = 0
        self.analysis_active = False
        self.vel_active = False
        self.video_playing = False
        self.after_id = None
        self.img_result_original = None
        self.zoom_factor = 1.0
        self.roi_zoom = None
        self.show_edges = False
        self.pan_x_var = FakeVar()
        self.pan_y_var = FakeVar()
        self.video_slider_var = FakeVar(0)
        self.video_slider = DummyWidget()
        self.lbl_frame_counter = DummyWidget()
        self.lbl_status = DummyWidget()
        self.canvas_view = DummyWidget()
        self.table_container = DummyWidget()
        self.slider_pan_lateral = DummyWidget()
        self.slider_pan_inferior = DummyWidget()
        self.btn_play = DummyWidget()
        self.frames_rendered = []
        self.scheduled = []
        self.cancelled = []
        self._viewport_frame = None
    def _render_view(self, frame, anchor=None):
        self.frames_rendered.append(frame.copy())
    def after(self, delay, fn):
        self.scheduled.append((delay, fn))
        return len(self.scheduled)
    def after_cancel(self, token):
        self.cancelled.append(token)


# Compile the production display_frame method without importing unrelated GUI
# dependencies. This test exercises the exact source implementation.
viewport_file = Path(__file__).parents[1] / 'dropen3/ui/viewport.py'
viewport_ast = ast.parse(viewport_file.read_text(encoding='utf-8'))
viewport_class = next(node for node in viewport_ast.body if isinstance(node, ast.ClassDef) and node.name == 'ViewportMixin')
method = next(node for node in viewport_class.body if isinstance(node, ast.FunctionDef) and node.name == 'display_frame')
namespace = {}
exec(compile(ast.Module(body=[method], type_ignores=[]), str(viewport_file), 'exec'), namespace)
DualView.display_frame = namespace['display_frame']
media_file = Path(__file__).parents[1] / 'dropen3/workflows/media.py'
media_ast = ast.parse(media_file.read_text(encoding='utf-8'))
media_class = next(node for node in media_ast.body if isinstance(node, ast.ClassDef) and node.name == 'MediaMixin')
method = next(node for node in media_class.body if isinstance(node, ast.FunctionDef) and node.name == '_sync_frame_controls')
namespace = {}
exec(compile(ast.Module(body=[method], type_ignores=[]), str(media_file), 'exec'), namespace)
DualView._sync_frame_controls = namespace['_sync_frame_controls']


def make_video(path):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'MJPG'), 12, (32, 24))
    if not writer.isOpened():
        import pytest
        pytest.skip('MJPG video encoding unavailable')
    for n in range(6):
        writer.write(np.full((24, 32, 3), (n * 30, 60, 70), np.uint8))
    writer.release()
    return str(path)


def test_home_alternates_original_and_processed_without_crossing_timeline(tmp_path):
    original = make_video(tmp_path / 'video.avi')
    view = DualView()
    view.video_path = original
    view._activate_analysis_source(original)
    view.analysis_active = True
    view.current_frame_idx = 4
    view.total_frames = 6
    processed = np.full((24, 32, 3), 225, np.uint8)
    view.display_frame(processed)
    assert np.array_equal(view._analysis_latest_frame, processed)
    previous_results = view._analysis_latest_frame.copy()
    view.zoom_factor = 3.0

    view.show_source_home_view()
    assert view._active_media_view == 'original'
    assert np.mean(view._viewport_frame) < 150  # unmodified recorded video
    assert view._original_frame_idx == 0
    assert view.zoom_factor == 1.0  # raw and analyzed zoom are independent
    np.testing.assert_array_equal(view.img_result_original, previous_results)
    view._step_original_frame(1)
    view._step_original_frame(1)
    assert view._original_frame_idx == 2
    assert view.current_frame_idx == 4  # analysis timeline is independent
    assert view.analysis_active is True  # switching does not stop analysis

    new_processed = np.full((24, 32, 3), 190, np.uint8)
    before_raw = view._viewport_frame.copy()
    view.display_frame(new_processed)
    assert np.array_equal(view._viewport_frame, before_raw)
    assert np.array_equal(view._analysis_latest_frame, new_processed)

    view.show_analysis_home_view()
    assert view._active_media_view == 'analysis'
    assert np.array_equal(view._viewport_frame, new_processed)
    assert view.zoom_factor == 3.0
    assert view._original_frame_idx == 2
    assert view.current_frame_idx == 4
    assert view.analysis_active is True
    view.show_source_home_view()
    assert view._original_frame_idx == 2
    assert not np.array_equal(view._viewport_frame, previous_results)
    view._close_original_media()


def test_source_playback_is_scheduled_separately_from_analysis(tmp_path):
    view = DualView()
    path = make_video(tmp_path / 'separate.avi')
    view.video_path = path
    view._remember_original_media(path)
    view.show_source_home_view()
    view.analysis_active = True
    view.after_id = 'analysis-callback'
    view._toggle_original_playback()
    assert view._original_playing
    assert view._original_after_id != view.after_id
    view.show_analysis_home_view()
    assert not view._original_playing
    assert view.after_id == 'analysis-callback'
    assert 'analysis-callback' not in view.cancelled
    view._close_original_media()


def test_imported_source_image_is_kept_unchanged(tmp_path):
    path = tmp_path / 'image.png'
    raw = np.full((17, 31, 3), (20, 40, 90), np.uint8)
    assert cv2.imwrite(str(path), raw)
    view = DualView()
    view.video_path = str(path)
    view._activate_analysis_source(str(path))
    view.display_frame(np.full_like(raw, 250))
    view.show_source_home_view()
    np.testing.assert_array_equal(view._viewport_frame, raw)
    view.show_analysis_home_view()
    np.testing.assert_array_equal(view._viewport_frame, np.full_like(raw, 250))
    view._close_original_media()


def test_layout_preserves_independent_original_and_analyzed_controls():
    source = (Path(__file__).parents[1] / 'dropen3/ui/layout.py').read_text(encoding='utf8')
    import ast
    tree = ast.parse(source)
    layout = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'LayoutMixin')
    setup = next(n for n in layout.body if isinstance(n, ast.FunctionDef) and n.name == 'setup_ui')
    assignments = {}
    for n in ast.walk(setup):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
            for target in n.targets:
                assignments[ast.unparse(target)] = n.value
    expected = {
        'self.btn_home': ('Original', 'self.show_home_view'),
        'self.btn_analysis_home': ('Analyzed', 'self.show_analysis_home_view'),
        'self.btn_edge_detection': ('Edge Detection', 'self.edge_detection'),
    }
    for name, (label, command) in expected.items():
        call = assignments[name]
        assert ast.unparse(call.args[0]) == 'self.top_toolbar'
        kwargs = {k.arg: k.value for k in call.keywords}
        assert ast.literal_eval(kwargs['text']) == label
        assert ast.unparse(kwargs['command']) == command
    packs = {ast.unparse(n.func): n for n in ast.walk(setup)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'pack'}
    assert packs['self.btn_home.pack'].lineno < packs['self.btn_edge_detection.pack'].lineno < packs['separator.pack'].lineno < packs['self.btn_analysis_home.pack'].lineno < packs['self.btn_analyze.pack'].lineno
    kwargs = {k.arg: k.value for k in packs['btn_import.pack'].keywords}
    assert ast.unparse(kwargs['before']) == 'self.btn_home'
