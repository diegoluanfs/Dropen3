"""Edge Detection control indicates the underlying original-view state."""

import ast
from pathlib import Path

import cv2

from dropen3.ui.appearance import value
from test_edge_detection_home_isolation import EdgeView, source_image


class FakeButton:
    def __init__(self):
        self.config = {}
        self.history = []

    def configure(self, **kwargs):
        self.config.update(kwargs)
        self.history.append(kwargs.copy())


def assert_color(view, state):
    assert {key: view.btn_edge_detection.config[key] for key in ('fg_color','hover_color')} == {
        'fg_color': value('interface', f'edge_detection_{state}_color'),
        'hover_color': value('interface', f'edge_detection_{state}_hover_color'),
    }


def test_edge_button_toggle_red_on_blue_off_and_keep_original_unchanged(tmp_path):
    path = tmp_path / 'frame.png'
    raw = source_image()
    assert cv2.imwrite(str(path), raw)
    view = EdgeView()
    view.btn_edge_detection = FakeButton()
    view.video_path = str(path)

    view._remember_original_media(str(path))
    assert_color(view, 'off')

    view.edge_detection()
    assert view.show_edges is True
    assert_color(view, 'on')
    assert view._active_media_view == 'original'
    assert (view._original_frame == raw).all()

    # Merely visiting Analysis Home must not change Edge Detection's state.
    view.show_analysis_home_view()
    assert_color(view, 'on')
    view.edge_detection()
    assert view.show_edges is False
    assert_color(view, 'off')


def test_importing_new_media_and_reset_turn_button_blue(tmp_path):
    first = tmp_path / 'first.png'
    second = tmp_path / 'second.png'
    assert cv2.imwrite(str(first), source_image())
    assert cv2.imwrite(str(second), source_image())
    view = EdgeView()
    view.btn_edge_detection = FakeButton()
    view.video_path = str(first)
    view.edge_detection()
    assert_color(view, 'on')

    # Accepted import uses _remember_original_media, which turns edges off.
    view._remember_original_media(str(second))
    assert view.show_edges is False
    assert_color(view, 'off')

    view.edge_detection()
    assert_color(view, 'on')
    view._reset_media_homes()
    assert view.show_edges is False
    assert view.btn_edge_detection.config['fg_color'] == value('interface', 'media_action_disabled_color')


def test_button_is_not_activated_when_media_is_unavailable(tmp_path):
    view = EdgeView()
    view.btn_edge_detection = FakeButton()
    view.video_path = str(tmp_path / 'missing.png')
    view._sync_edge_detection_button()
    assert view.btn_edge_detection.config['fg_color'] == value('interface', 'media_action_disabled_color')
    view.edge_detection()
    assert view.show_edges is False
    assert view.btn_edge_detection.config['fg_color'] == value('interface', 'media_action_disabled_color')


def test_layout_creates_persistent_edge_button_with_initial_off_color():
    path = Path(__file__).resolve().parents[1] / 'dropen3/ui/layout.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    ui = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'LayoutMixin')
    setup = next(node for node in ui.body if isinstance(node, ast.FunctionDef) and node.name == 'setup_ui')
    assigns = [node for node in ast.walk(setup) if isinstance(node, ast.Assign)]
    edge_creation = [node for node in assigns if any(isinstance(target, ast.Attribute) and target.attr == 'btn_edge_detection' for target in node.targets)]
    assert len(edge_creation) == 1
    code = ast.unparse(edge_creation[0])
    assert 'edge_detection_off_color' in code
    assert 'edge_detection_off_hover_color' in code
    assert 'command=self.edge_detection' in code
