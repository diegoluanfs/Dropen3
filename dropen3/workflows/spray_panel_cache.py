"""Lossless, session-local export of the actual annotated spray frames."""
from pathlib import Path
from tempfile import TemporaryDirectory
import logging
import math
import os

import cv2
import numpy as np

LOG = logging.getLogger(__name__)


class SprayPanelError(ValueError):
    pass


class SprayPanelCache:
    def __init__(self, app):
        self.path = getattr(app, 'video_path', None)
        self.data = getattr(app, 'data', None)
        self.epoch = getattr(app, '_analyze_session_epoch', 0)
        self.directory = TemporaryDirectory(prefix='dropen3-spray-', ignore_cleanup_errors=True)
        self.shape = None
        self.failed = None

    def matches(self, app):
        return (getattr(app, 'current_mode', None) == 'SPRAY_IMPACT'
                and self.path == getattr(app, 'video_path', None)
                and self.data is getattr(app, 'data', None)
                and self.epoch == getattr(app, '_analyze_session_epoch', 0))

    def file(self, index):
        return Path(self.directory.name) / f'{int(index):09d}.png'

    def store(self, index, frame):
        if self.failed is not None:
            return
        try:
            ok, encoded = cv2.imencode('.png', frame, [cv2.IMWRITE_PNG_COMPRESSION, 1])
            if not ok:
                raise OSError('PNG encoding failed')
            path = self.file(index)
            temporary = path.with_suffix('.tmp')
            temporary.write_bytes(encoded.tobytes())
            os.replace(temporary, path)
            self.shape = frame.shape[:2]
        except (OSError, cv2.error, ValueError) as exc:
            self.failed = str(exc)
            LOG.warning('Spray panel cache unavailable: %s', exc)

    def require(self, app, indices):
        if not self.matches(app) or getattr(app, '_spray_panel_cache', None) is not self:
            raise SprayPanelError('The spray analysis session changed. Reopen the panel.')
        if self.failed is not None:
            raise SprayPanelError('The spray frame cache could not be saved. Check temporary disk space and restart the analysis.')
        missing = [i for i in indices if i < 0 or not self.file(i).is_file()]
        if missing:
            shown = ', '.join(map(str, missing[:8]))
            raise SprayPanelError(f'Annotated spray frames not available: {shown}. Run the analysis through the requested frames first.')

    def read(self, index, roi):
        try:
            frame = cv2.imdecode(np.frombuffer(self.file(index).read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
        except (OSError, cv2.error) as exc:
            raise SprayPanelError(f'Unable to read analyzed spray frame {index}.') from exc
        if frame is None:
            raise SprayPanelError(f'Unable to decode analyzed spray frame {index}.')
        ymin, ymax, xmin, xmax = roi
        h, w = frame.shape[:2]
        if not (0 <= ymin < ymax <= h and 0 <= xmin < xmax <= w):
            raise SprayPanelError('Crop ROI is outside the analyzed frame.')
        return cv2.cvtColor(frame[ymin:ymax, xmin:xmax], cv2.COLOR_BGR2RGB)

    def close(self):
        self.directory.cleanup()


def clear_spray_panel_cache(app):
    cache = getattr(app, '_spray_panel_cache', None)
    app._spray_panel_cache = None
    if cache is not None:
        cache.close()


def remember_spray_panel_frame(app, index, frame):
    if getattr(app, 'current_mode', None) != 'SPRAY_IMPACT':
        return
    cache = getattr(app, '_spray_panel_cache', None)
    if cache is None or not cache.matches(app) or index == 0:
        clear_spray_panel_cache(app)
        try:
            cache = app._spray_panel_cache = SprayPanelCache(app)
        except OSError as exc:
            LOG.warning('Unable to create spray panel cache: %s', exc)
            return
    cache.store(index, frame)


def current_spray_panel_cache(app):
    cache = getattr(app, '_spray_panel_cache', None)
    if cache is None or not cache.matches(app) or cache.shape is None:
        raise SprayPanelError('No annotated spray frames are available. Restart or run Spray & Secondary Droplets before exporting.')
    return cache


def validate_spray_request(app, cache, initial, times, fps, roi):
    if not math.isfinite(fps) or fps <= 0 or not times or not all(math.isfinite(t) for t in times):
        raise SprayPanelError('Enter finite target times and a positive recording FPS.')
    offsets = [(t / 1000.0) * fps for t in times]
    if not all(math.isfinite(t) for t in offsets):
        raise SprayPanelError('Target frame index is too large.')
    indices = [initial + int(round(t)) for t in offsets]
    cache.require(app, indices)
    h, w = cache.shape
    ymin, ymax, xmin, xmax = roi
    if not (0 <= ymin < ymax <= h and 0 <= xmin < xmax <= w):
        raise SprayPanelError('Crop ROI is outside the analyzed frame.')
    return indices
