"""Exact WLS export grid, preserving frame order and measured time."""
import numpy as np
import pytest
from PIL import ImageDraw

from dropen3.workflows.wls_masked_panel import sequence_indices, frame_time, make_panel
from dropen3.workflows.wls_panel_cache import PanelError


@pytest.mark.parametrize('rows,columns,expected', [
    (3, 1, [26, 36, 46]), (2, 1, [26, 36]),
    (2, 3, [26, 36, 46, 56, 66, 76]), (1, 1, [26]),
])
def test_exact_sequence(rows, columns, expected):
    assert sequence_indices('26', rows, columns, '10') == expected


@pytest.mark.parametrize('args', [
    (0, 2, 1, 10), (26, 0, 1, 10), (26, 1, 0, 10),
    (26, 1, 1, 0), (26, 2, 1, -10), ('26.5', 2, 1, 10),
    ('', 2, 1, 10), (26, 11, 6, 10), (26, 1, 7, 10),
])
def test_invalid_sequence(args):
    with pytest.raises(PanelError):
        sequence_indices(*args)


def test_time_matches_data_table():
    assert frame_time(26, 30) == pytest.approx(26/30)
    assert frame_time(36, 30) == pytest.approx(1.2)
    assert frame_time(46, 30) == pytest.approx(46/30)
    assert frame_time(26, 10000) == pytest.approx(.0026)
    for invalid in (0, -1, float('nan'), float('inf')):
        with pytest.raises(PanelError):
            frame_time(26, invalid)


class Cache:
    shape = (160, 320)
    def __init__(self, ids):
        self.records = {i: {'fps': 30., 'left_angle': 70., 'right_angle': 80.} for i in ids}
    def read(self, index, roi, overlays):
        if index not in self.records:
            raise PanelError(f'Frame {index} has no measurement.')
        return np.full((160, 320, 3), index, dtype=np.uint8)


def test_exact_grid_native_pixels_order_and_labels(monkeypatch):
    ids = sequence_indices(26, 2, 3, 10)
    cache = Cache(ids)
    labels = []
    original = ImageDraw.ImageDraw.text
    def spy(self, xy, text, *args, **kwargs):
        labels.append(text)
        return original(self, xy, text, *args, **kwargs)
    monkeypatch.setattr(ImageDraw.ImageDraw, 'text', spy)
    panel = make_panel(cache, ids, (0,160,0,320), (), columns=3, rows=2)
    assert panel.size == (976, 328)  # native 160 px tiles; 8 px inter-row gap
    data = np.array(panel)
    for pos, index in enumerate(ids):
        x = (pos % 3)*328
        y = (pos // 3)*168
        tile = data[y:y+160, x:x+320]
        assert np.all(tile[100:, :] == index)
        assert np.all(tile[:, 240:] == index)
        assert np.any(np.all(tile == (102, 102, 102), axis=2))
        assert np.any(np.all(tile == (255, 255, 255), axis=2))
    assert labels == [label for i in ids for label in
                      (f'Target: {i/30:.9g} s', f'Frame: {i}')]


def test_wrong_grid_and_missing_frame_are_rejected():
    cache = Cache([26,36])
    with pytest.raises(PanelError, match='Rows'):
        make_panel(cache, [26,36], (0,160,0,320), (), columns=1, rows=3)
    with pytest.raises(PanelError, match='46'):
        make_panel(cache, [26,36,46], (0,160,0,320), (), columns=1, rows=3)
