"""Focused regression tests for collaborator WLS diagnostics (Hysteresis only)."""
import ast
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import matplotlib
matplotlib.use('Agg', force=True)
import matplotlib.pyplot as plt

from dropen3.ui import wls_diagnostics as wls

ROOT = Path(__file__).resolve().parents[1]


def sample_app(name='first.avi', frame=12, shift=(0, 0)):
    app = SimpleNamespace(video_path=name)
    wls.clear_wls_history(app)
    before = np.zeros((120, 220), dtype=np.uint8)
    cv2.rectangle(before, (40, 20), (180, 95), 255, -1)
    x_left = np.arange(45., 54.)
    x_right = np.arange(155., 164.)
    left = np.column_stack((x_left, 65 + .16*(x_left-45.)**2))
    right = np.column_stack((x_right, 68 + .13*(x_right-164.)**2))
    binary_before = before.copy()
    wls.record_wls_frame(
        app, frame_idx=frame, fps=200, binary=before,
        left_points=left, right_points=right,
        left_contact=(45, 65), right_contact=(163, 68),
        left_angle=99.4, right_angle=102.1,
        offset_x=shift[0], offset_y=shift[1],
    )
    assert np.array_equal(before, binary_before)  # the binary viewer's pixels cannot be changed
    return app, before


def test_two_sides_one_frame_png_undisturbed_and_scientific_metadata():
    app, before = sample_app()
    assert len(app.wls_historico) == 2
    left, right = app.wls_historico
    assert {left['lado'], right['lado']} == {'esq', 'dir'}
    assert left['frame'] == 12 and left['source_index'] == 11
    assert left['peso_wls'][0] == 1.
    assert left['angulo_deg'] == 99.4
    assert left['bin_png'] is right['bin_png']  # compressed once, no repeated raw arrays
    assert np.array_equal(wls._load_binary(left), before)
    assert 'frame_real' not in left  # decoded from source on demand, not copied per record


def test_roi_offsets_keep_binary_local_and_video_original_global():
    app, before = sample_app(shift=(100, 50))
    left = app.wls_historico[0]
    assert left['x_contato_bin'] == 45
    assert left['x_contato'] == 145
    assert left['y_contato_bin'] == 65
    assert left['y_contato'] == 115
    assert left['x_pts'][0] == left['x_pts_bin'][0] + 100
    assert left['y_pts'][0] == left['y_pts_bin'][0] + 50
    fig = wls.make_wls_figure(left, raw_frame=np.zeros((250, 400, 3), dtype=np.uint8), binary_frame=before)
    try:
        # Main video and binary images have distinct, correct points and coordinates.
        top_axes = [ax for ax in fig.axes if ax.get_title().startswith(('1.', '2.', '3.'))]
        assert len(top_axes) == 3
        assert top_axes[0].collections[0].get_offsets()[0, 0] == 45
        assert top_axes[2].collections[0].get_offsets()[0, 0] == 145
    finally:
        plt.close(fig)


def test_six_panel_contains_wls_ols_residual_weights_and_configured_font():
    app, before = sample_app()
    fig = wls.make_wls_figure(app.wls_historico[0],
                              raw_frame=np.zeros((120, 220, 3), dtype=np.uint8),
                              binary_frame=before)
    try:
        titles = [a.get_title() for a in fig.axes if a.get_title()]
        assert len(titles) == 6
        assert 'Binary Zoom' in titles[0]
        assert 'WLS Weight Zoom' in titles[1]
        assert 'Original Frame' in titles[2]
        assert 'WLS vs. OLS' in titles[3]
        assert 'Residuals' in titles[4]
        assert 'WLS Weights' in titles[5]
        assert all(a.title.get_fontsize() == wls.appearance()['charts']['title'] for a in fig.axes if a.get_title())
        assert len(fig.axes) >= 9  # 6 data panels, colorbars and twin y axis
        assert 'WLS' in fig._suptitle.get_text() and 'OLS' in fig._suptitle.get_text()
    finally:
        plt.close(fig)


def test_history_isolated_per_video_and_nearest_frame_side():
    a, _ = sample_app(name='one.avi', frame=40)
    a.video_path = 'two.avi'
    assert wls._history_for_active_video(a) == []
    wls.clear_wls_history(a)
    assert a.wls_historico == [] and a.wls_last_frame is None
    b, _ = sample_app(name='two.avi', frame=100)
    record = wls._choose_record(wls._history_for_active_video(b), frame=90, side='dir')
    assert record['frame'] == 100 and record['lado'] == 'dir'


def test_both_workflows_collect_diagnostics_without_bin_tangent_overlay():
    src = (ROOT / 'dropen3/workflows/hysteresis.py').read_text(encoding='utf8')
    methods = {n.name: n for cls in ast.parse(src).body if isinstance(cls, ast.ClassDef)
               for n in cls.body if isinstance(n, ast.FunctionDef)}
    for name in ('processar_proximo_frame_wls', 'processar_proximo_frame_wls_novo'):
        segment = ast.get_source_segment(src, methods[name])
        assert 'record_wls_frame(' in segment
        assert 'desenhar_wls_em_binaria(' not in segment
        assert 'show_binary_preview(' in segment
    assert 'clear_wls_history(self)' in ast.get_source_segment(src, methods['run_histerese_wls'])
    assert 'clear_wls_history(self)' in ast.get_source_segment(src, methods['run_histerese_wls_primeiro_frame'])
    src_actions = (ROOT / 'dropen3/ui/actions.py').read_text(encoding='utf8')
    assert 'if type == "HIS_WLS_PAINEL_COMPLETO":' in src_actions
    # Chart labels moved from layout.py into the Analyze dropdown catalog.
    # Test the actual catalog entry and its connection to the plot dispatcher.
    from dropen3.ui.analyze_dropdown import items_for_mode

    matches = [
        item for item in items_for_mode('HIS')
        if item.code == 'HIS_WLS_PAINEL_COMPLETO'
    ]
    assert len(matches) == 1, 'WLS diagnostics must appear exactly once in Hysteresis Analyze'
    assert matches[0].label == 'WLS Full Diagnostic Panel'
    assert matches[0].kind == 'plot'
    assert matches[0].section == 'Diagnostics'

    src_layout = (ROOT / 'dropen3/ui/layout.py').read_text(encoding='utf8')
    layout = ast.parse(src_layout)
    layout_methods = {
        method.name: method
        for cls in layout.body if isinstance(cls, ast.ClassDef)
        for method in cls.body if isinstance(method, ast.FunctionDef)
    }
    assert 'show_analyze_options' in layout_methods
    assert 'items_for_mode' in ast.get_source_segment(src_layout, layout_methods['show_analyze_options'])
    assert '_run_analyze_dropdown_action' in layout_methods
    dispatch = ast.get_source_segment(src_layout, layout_methods['_run_analyze_dropdown_action'])
    assert 'self.plot_graph(code)' in dispatch


def test_binary_degraded_gracefully_if_source_disappears():
    app, before = sample_app(name='/path/unavailable/never-existed.avi')
    fig = wls.make_wls_figure(app.wls_historico[0])
    try:
        assert len([a for a in fig.axes if a.get_title()]) == 6
        # Binary persisted even though original file no longer exists.
        assert len(fig.axes[0].images) == 1
    finally:
        plt.close(fig)
