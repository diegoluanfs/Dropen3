"""Session-local, lossless replay of recorded Drop Impact display commands."""
import hashlib
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
import zlib

import cv2

from .impact_overlay_layers import ALL, replay
from .wls_panel_cache import PanelError

LOG = logging.getLogger(__name__)
METHODS = {'DROP_TERCEIRO', 'DROP_QUARTO'}


def fingerprint(frame):
    return hashlib.sha256(frame.tobytes()).hexdigest()


class ImpactFrameOverlays:
    def __init__(self, app):
        self.session = session(app)
        self.data = getattr(app, 'data', None)
        self.directory = TemporaryDirectory(prefix='dropen3-impact-overlays-', ignore_cleanup_errors=True)
        self.failed = False

    def matches(self, app):
        return self.session == session(app) and self.data is getattr(app, 'data', None)

    def file(self, index):
        return Path(self.directory.name) / f'{int(index):09d}.json.zlib'

    def close(self):
        self.directory.cleanup()


def session(app):
    return (getattr(app, 'video_path', None), getattr(app, 'current_mode', None),
            getattr(app, 'ultimo_metodo_selecionado', None), getattr(app, '_analyze_session_epoch', 0))


def remember_impact_overlays(app, index, annotated, recorder):
    """Never interrupt analysis if recording or temporary storage fails."""
    cache = getattr(app, '_impact_frame_overlays', None)
    try:
        if cache is None or not cache.matches(app) or index == 0:
            if cache is not None:
                cache.close()
            app._impact_frame_overlays = cache = ImpactFrameOverlays(app)
        if cache.failed:
            return
        if recorder.failed or recorder.raw is None:
            raise ValueError('Drawing recording failed')
        record = dict(raw=fingerprint(recorder.raw), annotated=fingerprint(annotated),
                      shape=list(annotated.shape), commands=recorder.commands)
        target = cache.file(index)
        tmp = target.with_suffix('.tmp')
        tmp.write_bytes(zlib.compress(json.dumps(record, allow_nan=False, separators=(',', ':')).encode(), 1))
        tmp.replace(target)
    except (OSError, ValueError, TypeError, OverflowError, MemoryError, cv2.error) as exc:
        if cache is not None:
            cache.failed = True
        LOG.warning('Impact overlay recording unavailable: %s', exc)


def render_impact_overlays(app, index, raw, selected):
    """Replay original drawing geometry, not a new segmentation or measurement."""
    cache = getattr(app, '_impact_frame_overlays', None)
    if cache is None or not cache.matches(app) or cache.failed or not cache.file(index).is_file():
        raise PanelError(f'Analyzed overlays unavailable for frame {index}. Run the current Drop Impact analysis through the requested frames again.')
    try:
        record = json.loads(zlib.decompress(cache.file(index).read_bytes()))
        if list(raw.shape) != record['shape'] or fingerprint(raw) != record['raw']:
            raise PanelError(f'Source frame {index} differs from the analyzed frame. Restart the analysis.')
        full = replay(raw, record['commands'], ALL)
        if fingerprint(full) != record['annotated']:
            raise PanelError(f'Overlay replay differs from analyzed frame {index}. Restart the analysis.')
        return full if selected is None or ALL.issubset(selected) else replay(raw, record['commands'], selected)
    except PanelError:
        raise
    except (OSError, ValueError, TypeError, KeyError, OverflowError, zlib.error, cv2.error) as exc:
        raise PanelError(f'Unable to retrieve analyzed overlays for frame {index}. Restart the analysis.') from exc
