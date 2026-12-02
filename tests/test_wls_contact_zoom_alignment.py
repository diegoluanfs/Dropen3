"""The three WLS image previews open with one contact-relative pixel viewport.

The binary frame can be cropped and have different image dimensions.  Those
facts must not silently alter the default zoom relative to the source image.
"""
import matplotlib
matplotlib.use('Agg', force=True)
import matplotlib.pyplot as plt
import numpy as np
import pytest

from dropen3.ui.wls_diagnostics import make_wls_figure, _contact_relative_zoom
from dropen3.ui.appearance import appearance


def sample_record(side='esq', crop=(130, 150), vary_binary_points=False):
    xs = np.linspace(250, 310, 30)
    ys = 333 + .012 * (xs - 250)**2
    i_contact = 0 if side == 'esq' else -1
    contact = (float(xs[i_contact]), float(ys[i_contact]))
    ox, oy = crop
    xb = xs - ox
    yb = ys - oy
    if vary_binary_points:
        # Even if the recorded binary points cover a narrower subset,
        # they cannot change the default zoom of the common video instant.
        xb = contact[0] - ox + .6 * (xs - contact[0])
        yb = contact[1] - oy + .6 * (ys - contact[1])
    distances = np.abs(xs-contact[0])
    weights = np.exp(-distances/max(float(distances.max()), 1.0))
    return dict(
        frame=120, lado=side,
        x_contato=contact[0], y_contato=contact[1],
        x_contato_bin=contact[0]-ox, y_contato_bin=contact[1]-oy,
        x_pts=xs.tolist(), y_pts=ys.tolist(),
        x_pts_bin=xb.tolist(), y_pts_bin=yb.tolist(),
        dist_px=distances.tolist(), peso_wls=weights.tolist(),
    )


def _panels(fig):
    axes = [ax for ax in fig.axes if ax.get_title()]
    assert len(axes) == 6
    return axes[:3]


@pytest.mark.parametrize('side', ['esq', 'dir'])
@pytest.mark.parametrize('with_frames', [True, False])
def test_binary_previews_share_original_zoom_relative_to_contact(side, with_frames):
    record = sample_record(side, vary_binary_points=True)
    original = {key: val.copy() if isinstance(val, list) else val
                for key, val in record.items()}
    source_frame = np.zeros((620, 650, 3), dtype=np.uint8) if with_frames else None
    binary_frame = np.zeros((400, 360), dtype=np.uint8) if with_frames else None
    fig = make_wls_figure(record, raw_frame=source_frame, binary_frame=binary_frame)
    try:
        ax_bin, ax_weights, ax_real = _panels(fig)
        xlim_real = np.array(ax_real.get_xlim())
        ylim_real = np.array(ax_real.get_ylim())
        dx = record['x_contato']-record['x_contato_bin']
        dy = record['y_contato']-record['y_contato_bin']
        for ax in (ax_bin, ax_weights):
            # Same pixel distance from contact to each border, after
            # translating ROI-local coordinates into original coordinates.
            np.testing.assert_allclose(ax.get_xlim(), xlim_real-dx, atol=1e-10)
            np.testing.assert_allclose(ax.get_ylim(), ylim_real-dy, atol=1e-10)
            assert np.ptp(ax.get_xlim()) == pytest.approx(np.ptp(xlim_real))
            assert np.ptp(ax.get_ylim()) == pytest.approx(np.ptp(ylim_real))
        assert ax_bin.get_xlim() == pytest.approx(ax_weights.get_xlim())
        assert ax_bin.get_ylim() == pytest.approx(ax_weights.get_ylim())
        # Distance between contact and graph edges is standardized, and
        # all original estimator points remain inside the reference zoom.
        assert xlim_real[0] < min(record['x_pts']) <= max(record['x_pts']) < xlim_real[1]
        assert ylim_real[1] < min(record['y_pts']) <= max(record['y_pts']) < ylim_real[0]
        assert record == original
    finally:
        plt.close(fig)


def test_contact_zoom_padding_is_read_from_appearance_configuration(monkeypatch):
    from dropen3.ui import wls_diagnostics as diag
    xs = np.array([110., 120., 130.])
    ys = np.array([200., 201., 203.])
    small_zoom = diag._contact_relative_zoom(xs, ys, 110, 200)
    cfg = appearance()
    cfg['charts']['diagnostic_contact_zoom_padding_ratio'] = 0.5
    monkeypatch.setattr(diag, 'appearance', lambda: cfg)
    large_zoom = diag._contact_relative_zoom(xs, ys, 110, 200)
    assert large_zoom[1]-large_zoom[0] > small_zoom[1]-small_zoom[0]
    assert large_zoom[3]-large_zoom[2] > small_zoom[3]-small_zoom[2]


def test_zoom_reference_places_contact_in_field_of_view_for_tiny_cloud():
    limits = _contact_relative_zoom([100., 100.5, 101.],
                                    [350., 350.1, 350.2], 100, 350)
    x0, x1, y0, y1 = limits
    assert x0 < 0 < x1 and y0 < 0 < y1
    assert x1-x0 >= 2 * appearance()['charts']['diagnostic_contact_zoom_min_padding_px']
