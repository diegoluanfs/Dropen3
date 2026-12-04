"""Lossless, run-scoped copies of the masks already used by Binary Video."""
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import cv2
from ..ui.analyze_modeless import capture_session
from .wls_panel_cache import PanelError

MAX_BYTES = 2 * 1024**3


def session_key(app):
    return capture_session(app), getattr(app, 'current_mode', None)


class BinaryPanelCache:
    def __init__(self, app, capture, minimum):
        self.session = session_key(app)
        self.capture = capture
        self.minimum = minimum
        self.directory = TemporaryDirectory(prefix='dropen3-binary-', ignore_cleanup_errors=True)
        self.records = {}
        self.shape = None
        self.last_position = 0
        self.bytes = 0
        self.failed = None
        self.closed = False
        self.total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        self.file_fps = float(capture.get(cv2.CAP_PROP_FPS))
        if not math.isfinite(self.file_fps) or self.file_fps <= 0:
            self.file_fps = 0.0

    def close(self):
        self.closed = True
        self.directory.cleanup()
        self.records.clear()

    def store(self, index, mask):
        if self.failed or self.closed:
            return
        try:
            if mask.ndim != 2 or str(mask.dtype) != 'uint8' or not mask.size:
                raise ValueError('Expected a nonempty 8-bit binary mask.')
            if self.shape is None:
                self.shape = mask.shape
            if mask.shape != self.shape:
                raise ValueError('Binary mask dimensions changed during this run.')
            ok, encoded = cv2.imencode('.png', mask, [cv2.IMWRITE_PNG_COMPRESSION, 1])
            if not ok:
                raise ValueError('PNG encoding failed.')
            data = encoded.tobytes()
            size = len(data)
            if self.bytes - self.records.get(index, 0) + size > MAX_BYTES:
                raise ValueError('Binary export cache exceeded its 2 GiB limit.')
            (Path(self.directory.name) / f'{index}.png').write_bytes(data)
            self.bytes += size - self.records.get(index, 0)
            self.records[index] = size
        except (OSError, ValueError, MemoryError, cv2.error) as exc:
            self.failed = str(exc)

    def read(self, index):
        if self.failed or self.closed:
            raise PanelError(self.failed or 'Binary analysis session closed.')
        if index not in self.records:
            raise PanelError(f'No binary mask available for frame {index}.')
        try:
            import numpy as np
            data = (Path(self.directory.name)/f'{index}.png').read_bytes()
            mask = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
            if mask is None or mask.shape != self.shape or str(mask.dtype) != 'uint8':
                raise ValueError('Invalid cached mask.')
            return mask
        except (OSError, ValueError, MemoryError, cv2.error) as exc:
            raise PanelError(f'Cannot read binary frame {index}: {exc}') from exc


def begin_binary_frame(app, capture, minimum):
    """Called only after a successful decoder read, even if no mask follows."""
    try:
        position = int(capture.get(cv2.CAP_PROP_POS_FRAMES))
        if position < 1:
            raise ValueError('Invalid decoder position.')
        cache = getattr(app, '_binary_panel_cache', None)
        if (cache is None or cache.closed or cache.session != session_key(app)
                or cache.capture is not capture or cache.minimum != minimum
                or position <= cache.last_position):
            if cache is not None:
                cache.close()
            cache = BinaryPanelCache(app, capture, minimum)
            app._binary_panel_cache = cache
        cache.last_position = position
        cache.total = max(cache.total, position)
        app._binary_panel_cache_error = None
    except (AttributeError, TypeError, OSError, ValueError, OverflowError, MemoryError, cv2.error) as exc:
        # Export bookkeeping must never stop scientific analysis.
        app._binary_panel_cache_error = str(exc)
        cache = getattr(app, '_binary_panel_cache', None)
        if cache is not None:
            cache.failed = str(exc)


def remember_binary_mask(app, capture, mask):
    cache = getattr(app, '_binary_panel_cache', None)
    if (cache is None or cache.closed or cache.capture is not capture
            or cache.session != session_key(app) or not cache.last_position):
        return
    cache.store(cache.last_position - 1 + cache.minimum, mask)


def current_binary_cache(app):
    cache = getattr(app, '_binary_panel_cache', None)
    capture_name = 'cap_histerese' if getattr(app, 'current_mode', None) == 'HIS' else 'cap_vel'
    if (cache is None or cache.closed or cache.session != session_key(app)
            or cache.capture is not getattr(app, capture_name, None)):
        raise PanelError('No binary frames available for this session. Run the selected analysis first.')
    if cache.failed:
        raise PanelError('Binary export cache unavailable: ' + cache.failed)
    if not cache.records:
        raise PanelError('No binary masks have been produced yet.')
    return cache
