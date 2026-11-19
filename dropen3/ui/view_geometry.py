"""Display-only geometry. All boxes use half-open original-image pixel coordinates."""
from dataclasses import dataclass
import math
import cv2
import numpy as np

MAX_ZOOM = 32.0
ZOOM_STEP = 1.2


def clamp(value, lower, upper):
    return max(lower, min(value, upper))


def next_zoom(current, factor):
    return clamp(current * factor, 1.0, MAX_ZOOM)


@dataclass(frozen=True)
class ViewTransform:
    source: tuple[int, int, int, int]
    display: tuple[int, int, int, int]

    def pixel(self, x, y, *, clip=False):
        x0, y0, x1, y1 = self.source
        dx, dy, dw, dh = self.display
        if not clip and not (dx <= x < dx + dw and dy <= y < dy + dh):
            return None
        # Match nearest-neighbor pixel sampling (pixel centers).
        px = x0 + math.floor((x - dx + 0.5) * (x1 - x0) / dw)
        py = y0 + math.floor((y - dy + 0.5) * (y1 - y0) / dh)
        return clamp(px, x0, x1 - 1), clamp(py, y0, y1 - 1)

    def selection(self, start, end):
        a, b = self.pixel(*start, clip=True), self.pixel(*end, clip=True)
        return min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]) + 1, max(a[1], b[1]) + 1


def viewport_transform(width, height, view_width, view_height, zoom=1.0,
                       pan=(0.5, 0.5), roi=None, anchor=None):
    """Fit first, then magnify inside a fixed surface; pan is normalized."""
    vw, vh = max(1, view_width), max(1, view_height)
    x0, y0, x1, y1 = 0, 0, width, height
    if roi is not None:
        left, top, right, bottom = roi
        left, right = clamp(left, 0, width), clamp(right, 0, width)
        top, bottom = clamp(top, 0, height), clamp(bottom, 0, height)
        if right > left and bottom > top:
            x0, y0, x1, y1 = left, top, right, bottom
    bw, bh = x1 - x0, y1 - y0
    scale = min(vw / bw, vh / bh) * clamp(zoom, 1.0, MAX_ZOOM)
    cw = max(1, min(bw, int(vw / scale + 1e-9)))
    ch = max(1, min(bh, int(vh / scale + 1e-9)))
    dw, dh = min(vw, max(1, round(cw * scale))), min(vh, max(1, round(ch * scale)))
    dx, dy = (vw - dw) // 2, (vh - dh) // 2
    if anchor is None:
        sx = x0 + round(clamp(pan[0], 0, 1) * (bw - cw))
        sy = y0 + round(clamp(pan[1], 0, 1) * (bh - ch))
    else:
        px, py, mx, my = anchor
        sx = clamp(round(px + 0.5 - (mx - dx + 0.5) * cw / dw), x0, x1 - cw)
        sy = clamp(round(py + 0.5 - (my - dy + 0.5) * ch / dh), y0, y1 - ch)
    pan_x = (sx - x0) / (bw - cw) if bw > cw else 0.5
    pan_y = (sy - y0) / (bh - ch) if bh > ch else 0.5
    return ViewTransform((sx, sy, sx + cw, sy + ch), (dx, dy, dw, dh)), (pan_x, pan_y)


def render_pixels(frame, transform):
    """No averaging when magnifying. Never modify the input or measurement data."""
    x0, y0, x1, y1 = transform.source
    _, _, dw, dh = transform.display
    crop = frame[y0:y1, x0:x1]
    if (dw, dh) == (crop.shape[1], crop.shape[0]):
        return crop.copy()
    if dw >= crop.shape[1] and dh >= crop.shape[0]:
        # Use the same integer pixel-center convention as ViewTransform.pixel.
        # OpenCV backend tie rounding can otherwise differ at half-pixel centers.
        xs = ((2 * np.arange(dw, dtype=np.int64) + 1) * crop.shape[1]) // (2 * dw)
        ys = ((2 * np.arange(dh, dtype=np.int64) + 1) * crop.shape[0]) // (2 * dh)
        return crop[ys[:, None], xs[None, :]]
    return cv2.resize(crop, (dw, dh), interpolation=cv2.INTER_AREA)
