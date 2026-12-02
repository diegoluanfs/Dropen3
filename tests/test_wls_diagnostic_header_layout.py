"""WLS panel header UX: parameter metadata belongs beside, not under, the title."""
from __future__ import annotations

import matplotlib
matplotlib.use('Agg', force=True)
import matplotlib.pyplot as plt
import numpy as np
import pytest

from dropen3.ui.appearance import appearance
from dropen3.ui.wls_diagnostics import make_wls_figure


def _record(requested: int | None, side: str = 'esq') -> dict:
    x = np.linspace(170, 215, 24)
    y = 420 + 0.04*(x - 170)**2
    contact_idx = 0 if side == 'esq' else -1
    contact_x = float(x[contact_idx])
    distances = np.abs(x - contact_x)
    weights = np.exp(-distances / max(float(distances.max()), 1.0))
    return dict(
        lado=side, frame=120, x_contato=contact_x,
        y_contato=float(y[contact_idx]),
        x_contato_bin=contact_x, y_contato_bin=float(y[contact_idx]),
        x_pts=x.tolist(), y_pts=y.tolist(),
        x_pts_bin=x.tolist(), y_pts_bin=y.tolist(),
        peso_wls=weights.tolist(), dist_px=distances.tolist(),
        tangent_points_requested=requested,
    )


@pytest.mark.parametrize('side', ('esq', 'dir'))
def test_requested_and_used_points_share_one_header_row_with_clear_chart_gap(side):
    record = _record(60, side)
    fig = make_wls_figure(record,
                          raw_frame=np.zeros((510, 260, 3), dtype=np.uint8),
                          binary_frame=np.zeros((510, 260), dtype=np.uint8))
    try:
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        main_header = fig._suptitle
        metadata = [t for t in fig.texts
                    if t is not main_header and 'Tangent Points requested:' in t.get_text()]
        assert len(metadata) == 1
        tag = metadata[0]
        side_label = 'LEFT' if side == 'esq' else 'RIGHT'
        assert tag.get_text() == f'Tangent Points requested: 60  |  Points used ({side_label}): 24'
        assert tag.get_color() == appearance()['charts']['diagnostic_metadata_color']

        main_bbox = main_header.get_window_extent(renderer)
        tag_bbox = tag.get_window_extent(renderer)
        # One horizontal line, with the tag to the right of the main title.
        assert abs((main_bbox.y0+main_bbox.y1)/2 - (tag_bbox.y0+tag_bbox.y1)/2) < 3
        assert tag_bbox.x0 >= main_bbox.x1 + 8

        axes = [ax for ax in fig.axes if ax.get_title()]
        assert len(axes) == 6
        top_title_boxes = [ax.title.get_window_extent(renderer) for ax in axes[:3]]
        # Make the margin real on the rendered canvas, not just numerical fractions.
        assert min(main_bbox.y0, tag_bbox.y0) - max(box.y1 for box in top_title_boxes) > 12
        # No loss of diagnostic information or changes in the plotting geometry.
        all_boxes = [ax.get_position().bounds for ax in axes]
        assert max(box[2] for box in all_boxes) - min(box[2] for box in all_boxes) < 1e-6
        assert max(box[3] for box in all_boxes) - min(box[3] for box in all_boxes) < 1e-6
    finally:
        plt.close(fig)


def test_header_without_requested_count_has_no_empty_secondary_line():
    record = _record(None)
    fig = make_wls_figure(record)
    try:
        assert 'Full WLS Diagnostic' in fig._suptitle.get_text()
        assert not any('Tangent Points requested:' in t.get_text() for t in fig.texts)
    finally:
        plt.close(fig)
