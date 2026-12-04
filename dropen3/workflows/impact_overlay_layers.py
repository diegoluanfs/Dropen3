"""Replay exact OpenCV drawing commands without changing scientific processing."""
import json
import logging
import os
import zipfile
from pathlib import Path

import cv2
import numpy as np

from .wls_panel_cache import PanelError

LOG = logging.getLogger(__name__)
DRAW_OPS = frozenset(('line', 'drawContours', 'circle', 'ellipse', 'polylines',
                      'rectangle', 'putText', 'arrowedLine', 'drawMarker', 'fillPoly', 'fillConvexPoly'))
COMMON = {'contour': 'Droplet contour', 'baseline': 'Baseline',
          'base_diameter': 'Contact / base diameter (red)',
          'envelope_diameter': 'Droplet envelope diameter (blue)', 'height': 'Droplet height (magenta)',
          'other': 'Other annotations'}
SPRAY = {'secondary_above': 'Secondary droplets above baseline',
         'secondary_below': 'Secondary droplets below baseline',
         'secondary_centers': 'Secondary droplet centers',
         'spray_hull': 'Spray convex hull', 'spray_cone': 'Spray cone / bounds',
         'spray_angles': 'Spray cone angle arcs',
         'preimpact_ellipse': 'Pre-impact diameter ellipse',
         'primary_centroid': 'Main droplet center'}
ALL = frozenset((*COMMON, *SPRAY))


def overlay_labels(spray, envelope_only=False):
    labels = {k:v for k,v in COMMON.items() if k != 'other'}
    if envelope_only:
        labels.pop('envelope_diameter')
        labels['base_diameter'] = 'Envelope diameter (red)'
    return {**labels, **(SPRAY if spray else {}), 'other': COMMON['other']}


def pack(value):
    if isinstance(value, np.ndarray):
        if value.dtype.kind not in 'iufb':
            raise ValueError('Unsupported contour dtype')
        return {'array': value.tolist(), 'dtype': value.dtype.str, 'shape': value.shape}
    if isinstance(value, np.generic):
        return pack(value.item())
    if isinstance(value, (tuple,list)):
        return {'tuple' if isinstance(value,tuple) else 'list': [pack(v) for v in value]}
    if isinstance(value, dict):
        return {str(k):pack(v) for k,v in value.items()}
    if value is None or isinstance(value,(int,float,str,bool)):
        return value
    raise TypeError(f'Unsupported drawing argument: {type(value).__name__}')


def unpack(value):
    if not isinstance(value,dict): return value
    if 'array' in value and 'dtype' in value and 'shape' in value:
        return np.asarray(value['array'],dtype=value['dtype']).reshape(value['shape'])
    if set(value)=={'tuple'}: return tuple(unpack(v) for v in value['tuple'])
    if set(value)=={'list'}: return [unpack(v) for v in value['list']]
    return {k:unpack(v) for k,v in value.items()}


def replay(raw, commands, selected):
    result=raw.copy()
    for category,name,args,kwargs in commands:
        if category not in ALL or name not in DRAW_OPS:
            raise PanelError('Unknown overlay command. Restart the analysis.')
        if category in selected:
            getattr(cv2,name)(result,*unpack(args),**unpack(kwargs))
    return result


class OverlayRecorder:
    def __init__(self, frame):
        self.commands=[]
        self.failed=False
        self.raw=None
        if frame is not None:
            try: self.raw=frame.copy()
            except (MemoryError, ValueError): self.failed=True

    def draw(self, category, name, operation, frame, *args, **kwargs):
        # Snapshot mutable contour arrays before the original call. No drawing is
        # suppressed during analysis, even when recording fails.
        if not self.failed:
            try:
                self.commands.append((category,name,pack(args),pack(kwargs)))
            except (MemoryError,ValueError,TypeError,OverflowError): self.failed=True
        return operation(frame,*args,**kwargs)

    def render(self, annotated, selected):
        if selected is None or ALL.issubset(selected): return annotated
        if self.failed or self.raw is None:
            raise PanelError('Overlay evidence is unavailable for this frame.')
        return render_verified(self.raw,self.commands,annotated,selected)


def render_verified(raw, commands, annotated, selected):
    try:
        if not np.array_equal(replay(raw,commands,ALL),annotated):
            raise PanelError('The recorded overlays do not reproduce the analyzed frame. Select all overlays or restart the analysis.')
        return replay(raw,commands,selected)
    except (cv2.error, TypeError, KeyError, OverflowError) as exc:
        raise PanelError('Unable to replay the recorded overlays.') from exc


def sidecar(cache,index):
    return cache.file(index).with_suffix('.layers.zip')


def store_spray_layers(app,index,frame,recorder):
    """Use the same session-owned directory as the existing annotated PNGs."""
    cache=getattr(app,'_spray_panel_cache',None)
    if cache is None or not cache.matches(app): return
    path=sidecar(cache,index); temp=path.with_suffix('.tmp')
    try:
        path.unlink(missing_ok=True)
        if cache.failed or recorder.failed or recorder.raw is None or not cache.file(index).is_file(): return
        ok,png=cv2.imencode('.png',recorder.raw,[cv2.IMWRITE_PNG_COMPRESSION,1])
        if not ok: raise ValueError('Raw frame PNG encoding failed')
        with zipfile.ZipFile(temp,'w') as z:
            z.writestr('raw.png',png.tobytes())
            z.writestr('commands.json',json.dumps(recorder.commands,allow_nan=False,separators=(',',':')),compress_type=zipfile.ZIP_DEFLATED)
        os.replace(temp,path)
    except (OSError,ValueError,TypeError,OverflowError,MemoryError,cv2.error,zipfile.BadZipFile) as exc:
        if not getattr(cache,'_overlay_warning',False):
            LOG.warning('Spray overlay evidence unavailable: %s',exc); cache._overlay_warning=True
        try: temp.unlink(missing_ok=True)
        except OSError: pass


def read_spray_layers(cache,index,roi,selected):
    if selected is None or ALL.issubset(selected): return cache.read(index,roi)
    path=sidecar(cache,index)
    if not path.is_file():
        raise PanelError(f'Frame {index} has no separate overlays. Run Spray & Secondary Droplets again after installing the update.')
    try:
        with zipfile.ZipFile(path) as z:
            raw=cv2.imdecode(np.frombuffer(z.read('raw.png'),np.uint8),cv2.IMREAD_COLOR)
            commands=json.loads(z.read('commands.json'))
        if raw is None: raise ValueError('Invalid raw image')
        h,w=cache.shape
        annotated=cv2.cvtColor(cache.read(index,(0,h,0,w)),cv2.COLOR_RGB2BGR)
        rendered=render_verified(raw,commands,annotated,selected)
        y0,y1,x0,x1=roi
        if not (0<=y0<y1<=h and 0<=x0<x1<=w): raise PanelError('Crop ROI is outside the analyzed frame.')
        return cv2.cvtColor(rendered[y0:y1,x0:x1],cv2.COLOR_BGR2RGB)
    except PanelError: raise
    except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,cv2.error) as exc:
        raise PanelError(f'Unable to read separate overlays for frame {index}. Restart the analysis.') from exc
