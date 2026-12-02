"""Visual contract: equal plot boxes, readable typography, and official branding."""
import ast
from pathlib import Path

import matplotlib
matplotlib.use('Agg', force=True)
import matplotlib.pyplot as plt
import numpy as np

from dropen3.ui.appearance import appearance, figure_size
from dropen3.ui.analysis_plots import style_analysis_plots
from dropen3.ui import wls_diagnostics as diag

ROOT = Path(__file__).resolve().parents[1]


def _example_record():
    x = np.linspace(8, 22, 9)
    y = 70 + 0.08 * (x - 15) ** 2
    weights = np.exp(-abs(x - 8) / 14)
    return {
        'lado': 'esq', 'frame': 16, 'x_contato': 8., 'y_contato': float(y[0]),
        'x_contato_bin': 8., 'y_contato_bin': float(y[0]),
        'x_pts': list(x), 'y_pts': list(y), 'x_pts_bin': list(x), 'y_pts_bin': list(y),
        'peso_wls': list(weights), 'dist_px': list(abs(x-8)),
    }


def test_wls_six_axes_identical_boxes_and_bold_labels_without_changing_binary():
    binary = np.zeros((120, 180), dtype=np.uint8)
    binary[15:100, 20:160] = 255
    orig = binary.copy()
    source = np.dstack([binary] * 3)
    record = _example_record()
    stored_points = list(record['x_pts'])
    fig = diag.make_wls_figure(record, binary_frame=binary, raw_frame=source)
    try:
        fig.canvas.draw()
        axes = [ax for ax in fig.axes if ax.get_title()]
        assert len(axes) == 6
        bounds = [ax.get_position().bounds for ax in axes]
        widths = [b[2] for b in bounds]
        heights = [b[3] for b in bounds]
        assert max(widths) - min(widths) < 1e-6, widths
        assert max(heights) - min(heights) < 1e-6, heights
        assert all(ax.xaxis.label.get_fontweight() == 'bold' for ax in axes)
        assert all(ax.yaxis.label.get_fontweight() == 'bold' for ax in axes)
        assert all(ax.title.get_fontweight() == 'bold' for ax in axes)
        assert len(fig.axes) >= 10   # six plots, three independent colour bars, twin Y
        assert np.array_equal(binary, orig)
        assert record['x_pts'] == stored_points
        # Pixel aspect on all three video panels must remain undistorted.
        for ax in axes[:3]:
            xs, ys = ax.get_xlim(), ax.get_ylim()
            pixel_ratio = abs((ys[1]-ys[0])/(xs[1]-xs[0]))
            assert abs(pixel_ratio - appearance()['charts']['panel_box_aspect']) < 1e-8
    finally:
        plt.close(fig)


def test_other_charts_share_layout_typography_and_keep_values():
    fig, axes = plt.subplots(3, 1, figsize=(4, 4), sharex=True)
    lines = []
    for i, ax in enumerate(axes):
        line, = ax.plot([0, 1, 2], [i, i+3, i+5], label='Measurements')
        lines.append(line)
        ax.set_title(f'Plot {i}')
        ax.set_xlabel('Time (s)')
        ax.set_ylabel('Angle (°)')
    previous = set(plt.get_fignums()) - {fig.number}
    try:
        style_analysis_plots(plt, 'HIS_MULT', previous)
        fig.canvas.draw()
        charts = appearance()['charts']
        assert tuple(fig.get_size_inches()) == figure_size(3)
        assert all(ax.xaxis.label.get_fontweight() == charts['axis_label_weight'] for ax in axes)
        assert all(ax.yaxis.label.get_fontweight() == charts['axis_label_weight'] for ax in axes)
        assert all(ax.title.get_fontsize() == charts['title'] for ax in axes)
        widths = [ax.get_position().width for ax in axes]
        assert max(widths) - min(widths) < 1e-6
        assert [list(line.get_ydata()) for line in lines] == [[0,3,5], [1,4,6], [2,5,7]]
    finally:
        plt.close(fig)


def test_main_titlebar_icon_kept_but_child_dialogs_now_own_extra_logo():
    layout = (ROOT / 'dropen3/ui/layout.py').read_text(encoding='utf8')
    tree = ast.parse(layout)
    setup = next(node for cls in tree.body if isinstance(cls, ast.ClassDef)
                 for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == 'setup_ui')
    contents = ast.get_source_segment(layout, setup)
    assert 'apply_window_icon(self)' in contents  # native title bar
    assert 'self.top_toolbar_logo_image' not in contents  # explicitly removed from beside Home
    assert 'self.logo_image' in contents  # sidebar retained
    assert 'draw_logo_band' not in contents
    selector = (ROOT / 'dropen3/ui/wls_diagnostics.py').read_text(encoding='utf8')
    assert "configure_child_window(win, 440, 310)" in selector
    assert "branded_dialog_heading(win, 'Select WLS frame and side'" in selector
