"""Display-only WLS panel snapshots, using Data Table frame numbering."""
import logging
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

LOG = logging.getLogger(__name__)
METHODS = {'WCA_WLS_DINAMICO': 'Weighted Least Squares',
           'WCA_WLS_PRIMEIRO_FRAME': 'WLS (Pre-deposited Drop)'}
OVERLAYS = ('contour', 'baseline', 'diameter', 'base_diameter', 'contacts', 'tangents')

class PanelError(ValueError):
    pass


def key(app):
    return (getattr(app, 'current_mode', None), getattr(app, 'ultimo_metodo_selecionado', None),
            getattr(app, 'video_path', None), getattr(app, '_analyze_session_epoch', 0))


def clear_wls_panel_cache(app):
    cache = getattr(app, '_wls_panel_cache', None)
    app._wls_panel_cache = None
    if cache is not None:
        cache.directory.cleanup()


def discard_wls_panel_frame(app, index):
    cache = getattr(app, '_wls_panel_cache', None)
    if cache is not None and cache.session == key(app):
        cache.records.pop(int(index), None)


def _point(p):
    return None if p is None else tuple(map(int, p))


def _angle(a):
    return float(a) if a is not None and math.isfinite(float(a)) else None


class WLSCache:
    def __init__(self, app):
        self.session = key(app)
        self.directory = TemporaryDirectory(prefix='dropen3-wls-panel-', ignore_cleanup_errors=True)
        self.records = {}
        self.shape = None
        self.failed = False

    def path(self, index, variant):
        return Path(self.directory.name) / f'{index:09d}-{variant}.png'

    def store(self, index, raw, annotated, *, fps, contour, baseline, left, right,
              left_angle, right_angle, base_diameter, diameter_points, diameter_roi):
        if self.failed:
            return
        try:
            if index < 1 or raw.shape != annotated.shape or not math.isfinite(fps) or fps <= 0:
                raise ValueError('Invalid frame metadata')
            if self.shape is not None and self.shape != raw.shape[:2]:
                raise ValueError('Frame dimensions changed')
            record = dict(fps=float(fps), contour=np.asarray(contour, dtype=np.int32).copy(),
                          baseline=int(baseline), left=_point(left), right=_point(right),
                          left_angle=_angle(left_angle), right_angle=_angle(right_angle),
                          base_diameter=float(base_diameter), diameter_points=tuple(map(_point, diameter_points)),
                          diameter_roi=tuple(map(int, diameter_roi)))
            for variant, frame in [('raw', raw), ('annotated', annotated)]:
                ok, encoded = cv2.imencode('.png', frame, [cv2.IMWRITE_PNG_COMPRESSION, 1])
                if not ok:
                    raise OSError('PNG encoding failed')
                target = self.path(index, variant)
                tmp = target.with_suffix('.tmp')
                tmp.write_bytes(encoded.tobytes())
                os.replace(tmp, target)
            self.shape = raw.shape[:2]
            self.records[int(index)] = record
        except (OSError, ValueError, TypeError, cv2.error) as exc:
            self.failed = True
            LOG.warning('WLS panel cache unavailable: %s', exc)

    def require(self, app, indices=()):
        if getattr(app, '_wls_panel_cache', None) is not self or key(app) != self.session:
            raise PanelError('Analysis session changed. Reopen the panel.')
        if self.failed:
            raise PanelError('WLS frame cache failed. Check temporary disk space and restart analysis.')
        if not self.records:
            raise PanelError('No measured WLS frames available. Run the analysis first.')
        missing = [i for i in indices if i not in self.records]
        if missing:
            raise PanelError('No measured frames available for: ' + ', '.join(map(str, missing[:12])) + '. Select frames listed in Data Table.')

    def read(self, index, roi, overlays=OVERLAYS):
        if index not in self.records:
            raise PanelError(f'Frame {index} has no measurement.')
        all_visible = set(overlays) == set(OVERLAYS)
        try:
            frame = cv2.imdecode(np.frombuffer(self.path(index, 'annotated' if all_visible else 'raw').read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        except (OSError, cv2.error) as exc:
            raise PanelError(f'Unable to read frame {index}.') from exc
        if frame is None:
            raise PanelError(f'Unable to decode frame {index}.')
        if not all_visible:
            draw_overlays(frame, self.records[index], overlays)
        ymin, ymax, xmin, xmax = validate_roi(roi, frame.shape[:2])
        return cv2.cvtColor(frame[ymin:ymax, xmin:xmax], cv2.COLOR_BGR2RGB)


def remember_wls_panel_frame(app, index, raw, annotated, **metadata):
    session = key(app)
    if session[0] != 'HIS' or session[1] not in METHODS:
        return
    cache = getattr(app, '_wls_panel_cache', None)
    if cache is None or cache.session != session:
        clear_wls_panel_cache(app)
        try:
            cache = app._wls_panel_cache = WLSCache(app)
        except OSError as exc:
            LOG.warning('Unable to create WLS panel cache: %s', exc)
            return
    cache.store(index, raw, annotated, **metadata)


def current_cache(app):
    cache = getattr(app, '_wls_panel_cache', None)
    if cache is None:
        raise PanelError('No WLS panel frames available. Run or restart the selected WLS analysis.')
    cache.require(app)
    return cache


def validate_roi(roi, shape):
    y0, y1, x0, x1 = roi
    h, w = shape
    if not (0 <= y0 < y1 <= h and 0 <= x0 < x1 <= w):
        raise PanelError('Crop ROI must be within the full original frame.')
    return roi


def select_indices(text, mode, reference, fps):
    try:
        tokens = [x.strip() for x in text.split(',')]
        if not tokens or any(not x for x in tokens) or len(tokens) > 60:
            raise ValueError()
        if mode == 'Frame numbers':
            result = [int(x) for x in tokens]
        elif mode == 'Time (s)':
            if reference < 0 or not math.isfinite(fps) or fps <= 0:
                raise ValueError()
            result = [reference + round(float(x)*fps) for x in tokens]
        else:
            raise ValueError()
        if any(i < 1 for i in result) or len(set(result)) != len(result):
            raise ValueError()
        return result
    except (ValueError, OverflowError) as exc:
        raise PanelError('Enter 1–60 distinct, valid Data Table frames or times mapping to frames >= 1, separated by commas.') from exc


def draw_overlays(frame, r, visible):
    """Render only existing display geometry; never fit, segment or measure."""
    visible = set(visible)
    if 'diameter' in visible:
        x,y,w,h = r['diameter_roi']
        target = frame[y:y+h, x:x+w] if w > 0 and h > 0 else frame
        a,b = r['diameter_points']
        if a is not None and b is not None:
            cv2.line(target,a,b,(0,0,255),2)
    y = r['baseline']; p = r['left']; q = r['right']
    if 'contour' in visible:
        cv2.drawContours(frame,[r['contour']],-1,(0,255,0),1)
    if 'baseline' in visible:
        cv2.line(frame,(0,y),(frame.shape[1],y),(255,0,0),2)
    if 'base_diameter' in visible and p is not None and q is not None:
        cv2.line(frame,(p[0],y),(q[0],y),(0,255,255),2)
        cv2.putText(frame, f"Diam: {r['base_diameter']:.1f}px",(min(p[0],q[0]),y-8),cv2.FONT_HERSHEY_SIMPLEX,0.5,(0,255,255),1)
    for point, angle, sign in [(p,r['left_angle'],1),(q,r['right_angle'],-1)]:
        if point is None or angle is None:
            continue
        if 'contacts' in visible:
            cv2.circle(frame,point,4,(0,255,0),-1)
        if 'tangents' in visible:
            rad=math.radians(angle)
            end=(point[0]+sign*int(50*math.cos(rad)),point[1]-int(50*math.sin(rad)))
            cv2.line(frame,point,end,(0,0,255),2)
    return frame
