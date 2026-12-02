"""Regression contract: every scientific annotation is visible in the WLS dashboard.

The six-panel graphic is a read-only diagnostic. No arrays, binary masks or
measurement history may be modified merely to render it.
"""
import matplotlib
matplotlib.use('Agg', force=True)
import matplotlib.pyplot as plt
import numpy as np
import pytest

from dropen3.ui import wls_diagnostics
from dropen3.ui.appearance import appearance


def _sample_record(side='esq'):
    x = np.linspace(162, 215, 36)
    y = 420 + 0.13*(x-162)**1.35
    cx = float(x[0] if side == 'esq' else x[-1])
    distances = np.abs(x - cx)
    weights = np.exp(-distances / max(float(distances.max()), 1.0))
    return dict(lado=side, frame=120,
                x_contato=cx, y_contato=float(y[0] if side == 'esq' else y[-1]),
                x_contato_bin=cx, y_contato_bin=float(y[0] if side == 'esq' else y[-1]),
                x_pts=x.tolist(), y_pts=y.tolist(),
                x_pts_bin=x.tolist(), y_pts_bin=y.tolist(),
                peso_wls=weights.tolist(), dist_px=distances.tolist())


@pytest.mark.parametrize('side', ['esq', 'dir'])
def test_all_six_panels_keep_legends_and_diagnostic_layers(side):
    record = _sample_record(side)
    original = {k: v.copy() if isinstance(v, list) else v for k, v in record.items()}
    binary = np.zeros((500, 270), dtype=np.uint8)
    binary[200:455, 90:225] = 255
    image = np.repeat(binary[..., None], 3, axis=2)
    binary_before = binary.copy()
    image_before = image.copy()

    fig = wls_diagnostics.make_wls_figure(record, raw_frame=image, binary_frame=binary)
    try:
        fig.canvas.draw()
        axs = [axis for axis in fig.axes if axis.get_title()]
        assert len(axs) == 6
        legend_entries = [[t.get_text() for t in ax.get_legend().get_texts()] for ax in axs]
        assert 'Contact' in legend_entries[0]
        assert {'Contact', 'Points & Weights'} <= set(legend_entries[1])
        assert any(x.startswith('WLS Fit (') for x in legend_entries[2])
        assert any(x.startswith('OLS Fit (') for x in legend_entries[2])
        assert 'x_contact' in legend_entries[2]
        assert 'Local points' in legend_entries[3]
        assert 'x_contact' in legend_entries[3]
        assert 'Residual (size = weight)' in legend_entries[4]
        assert 'w · |residual|' in legend_entries[4]
        assert 'Weight w = exp(-d/d_max)' in legend_entries[5]
        assert 'Contour Y (px)' in legend_entries[5]

        for ax in (axs[2], axs[3]):
            contacts = [line for line in ax.lines if line.get_label() == 'x_contact']
            assert len(contacts) == 1
            assert contacts[0].get_linestyle() == ':'
            assert contacts[0].get_color() == '#00bb44'
            assert abs(contacts[0].get_xdata()[0] - record['x_contato']) < 1e-9

        assert any(collection.get_label() == 'Local points' for collection in axs[3].collections)
        assert any(collection.get_label() == 'Residual (size = weight)' for collection in axs[4].collections)

        # Legend ink must be in the corresponding chart, not beyond an edge.
        renderer = fig.canvas.get_renderer()
        for ax in axs:
            legend = ax.get_legend()
            assert legend is not None
            legend_rect = legend.get_window_extent(renderer)
            axis_rect = ax.get_window_extent(renderer)
            tolerance = 2
            assert legend_rect.x0 >= axis_rect.x0 - tolerance, ax.get_title()
            assert legend_rect.x1 <= axis_rect.x1 + tolerance, ax.get_title()
            assert legend_rect.y0 >= axis_rect.y0 - tolerance, ax.get_title()
            assert legend_rect.y1 <= axis_rect.y1 + tolerance, ax.get_title()

        boxes = [ax.get_position().bounds for ax in axs]
        assert max(b[2] for b in boxes)-min(b[2] for b in boxes) < 1e-6
        assert max(b[3] for b in boxes)-min(b[3] for b in boxes) < 1e-6
        assert all(ax.xaxis.label.get_fontweight() == appearance()['charts']['axis_label_weight'] for ax in axs)
        assert np.array_equal(binary, binary_before)
        assert np.array_equal(image, image_before)
        assert record == original
    finally:
        plt.close(fig)


def test_binary_viewer_stays_unchanged_by_diagnostic_annotations():
    import ast
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    src = (root/'dropen3/workflows/hysteresis.py').read_text(encoding='utf-8')
    funcs = {n.name: n for cls in ast.parse(src).body if isinstance(cls, ast.ClassDef)
             for n in cls.body if isinstance(n, ast.FunctionDef)}
    for name in ('processar_proximo_frame_wls', 'processar_proximo_frame_wls_novo'):
        segment = ast.get_source_segment(src, funcs[name])
        assert 'desenhar_wls_em_binaria' not in segment
