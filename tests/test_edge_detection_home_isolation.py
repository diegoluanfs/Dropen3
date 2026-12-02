"""Regression: Edge Detection is a display-only tool for original Home media."""

from __future__ import annotations

import ast
from pathlib import Path

import cv2
import numpy as np
import pytest

from dropen3.ui.source_edges import render_source_edges
from test_dual_home_context import DualView


# Reuse the exact application method without constructing a Tk root in CI.
ROOT = Path(__file__).resolve().parents[1]
seg_path = ROOT / 'dropen3/workflows/segmentation.py'
module_tree = ast.parse(seg_path.read_text(encoding='utf-8'))
segmentation_mixin = next(node for node in module_tree.body
                          if isinstance(node, ast.ClassDef) and node.name == 'SegmentationMixin')
method = next(node for node in segmentation_mixin.body
              if isinstance(node, ast.FunctionDef) and node.name == 'edge_detection')


class FakeMessageBox:
    def __init__(self):
        self.warnings = []

    def showwarning(self, title, detail):
        self.warnings.append((title, detail))


warnings = FakeMessageBox()
namespace = {'messagebox': warnings}
exec(compile(ast.Module(body=[method], type_ignores=[]), str(seg_path), 'exec'), namespace)
class EdgeView(DualView):
    edge_detection = namespace['edge_detection']


def source_image():
    source = np.zeros((120, 160, 3), dtype=np.uint8)
    cv2.rectangle(source, (40, 20), (115, 95), (220, 220, 220), -1)
    return source


def source_video(path):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'MJPG'), 10, (160, 120))
    if not writer.isOpened():
        pytest.skip('MJPG encoder unavailable')
    for index in range(5):
        image = np.zeros((120, 160, 3), dtype=np.uint8)
        cv2.circle(image, (30 + 20 * index, 62), 19, (235, 235, 235), -1)
        writer.write(image)
    writer.release()
    return str(path)


def test_old_edge_pipeline_matches_pure_renderer_without_mutating_pixels():
    source = source_image()
    before = source.copy()
    rendered, contour = render_source_edges(source)
    assert contour is not None
    blur = cv2.GaussianBlur(cv2.cvtColor(source, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    med = np.median(blur)
    lower = int(max(0, (1 - .33) * med))
    upper = int(min(255, (1 + .33) * med))
    edges = cv2.dilate(cv2.Canny(blur, lower, upper), np.ones((3, 3), np.uint8), iterations=1)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    original_largest = max(contours, key=cv2.contourArea)
    expected = source.copy()
    cv2.drawContours(expected, [original_largest], -1, (0, 255, 0), 2)
    np.testing.assert_array_equal(rendered, expected)
    np.testing.assert_array_equal(source, before)
    assert contour.shape == original_largest.shape


def test_edge_from_analysis_home_switches_to_original_without_mutating_analysis(tmp_path):
    raw = source_image()
    path = tmp_path / 'raw.png'
    assert cv2.imwrite(str(path), raw)
    view = EdgeView()
    view.video_path = str(path)
    view._activate_analysis_source(str(path))
    analysed = np.full_like(raw, (20, 100, 240))
    view.display_frame(analysed)
    previous = view._analysis_latest_frame.copy()
    scientific = view.img_result_original.copy()
    frame_index = 43
    view.current_frame_idx = frame_index
    view.analysis_active = True

    view.edge_detection()
    assert view._active_media_view == 'original'
    assert view.show_edges is True
    assert view._source_edge_contour is not None
    expected, _ = render_source_edges(raw)
    np.testing.assert_array_equal(view._viewport_frame, expected)
    np.testing.assert_array_equal(view._original_frame, raw)
    np.testing.assert_array_equal(view._analysis_latest_frame, previous)
    np.testing.assert_array_equal(view.img_result_original, scientific)
    assert view.current_frame_idx == frame_index
    assert view.analysis_active is True

    view.show_analysis_home_view()
    np.testing.assert_array_equal(view._viewport_frame, analysed)
    view.show_source_home_view()
    np.testing.assert_array_equal(view._viewport_frame, expected)
    view._close_original_media()


def test_edge_toggle_off_restores_source_preview_not_analysis_pixels(tmp_path):
    raw = source_image()
    path = tmp_path / 'raw.png'
    assert cv2.imwrite(str(path), raw)
    view = EdgeView()
    view.video_path = str(path)
    view._activate_analysis_source(str(path))
    view.display_frame(np.full_like(raw, 245))
    view.edge_detection()
    assert view.show_edges
    assert not np.array_equal(view._viewport_frame, raw)
    view.edge_detection()
    assert not view.show_edges
    assert view._source_edge_contour is None
    np.testing.assert_array_equal(view._viewport_frame, raw)
    assert view._analysis_latest_frame.mean() == 245
    view.show_analysis_home_view()
    np.testing.assert_array_equal(view._viewport_frame, np.full_like(raw, 245))
    view._close_original_media()


def test_original_video_navigation_recomputes_edges_from_each_raw_frame(tmp_path):
    path = source_video(tmp_path / 'frames.avi')
    view = EdgeView()
    view.video_path = path
    view._activate_analysis_source(path)
    view.display_frame(np.full((120, 160, 3), 245, np.uint8))
    view.analysis_active = True
    view.edge_detection()
    first = view._viewport_frame.copy()
    assert view._source_edge_contour is not None
    view._step_original_frame(1)
    second = view._viewport_frame.copy()
    assert view._original_frame_idx == 1
    assert not np.array_equal(first, second)
    expected, _ = render_source_edges(view._original_frame)
    np.testing.assert_array_equal(second, expected)
    np.testing.assert_array_equal(view._analysis_latest_frame, np.full((120, 160, 3), 245, np.uint8))
    # Ensure the source is not altered by the colorized preview.
    assert not np.array_equal(view._original_frame, view._viewport_frame)
    view.show_analysis_home_view()
    np.testing.assert_array_equal(view._viewport_frame, np.full((120, 160, 3), 245, np.uint8))
    view.show_source_home_view()
    np.testing.assert_array_equal(view._viewport_frame, second)
    view._close_original_media()


def test_missing_original_media_does_not_toggle_edges():
    warnings.warnings.clear()
    view = EdgeView()
    view.edge_detection()
    assert view.show_edges is False
    assert warnings.warnings


def test_loading_a_different_file_resets_the_old_edges_without_resetting_existing_analysis(tmp_path):
    path1 = tmp_path / 'first.png'
    path2 = tmp_path / 'second.png'
    assert cv2.imwrite(str(path1), source_image())
    assert cv2.imwrite(str(path2), source_image())
    view = EdgeView()
    view.video_path = str(path1)
    view.show_source_home_view()
    view.edge_detection()
    assert view.show_edges
    view.video_path = str(path2)
    view._remember_original_media(str(path2))
    assert view.show_edges is False
    assert view._source_edge_contour is None
    view.show_source_home_view()
    np.testing.assert_array_equal(view._viewport_frame, source_image())
    view._close_original_media()
