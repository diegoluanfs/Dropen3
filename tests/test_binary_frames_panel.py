from pathlib import Path
from types import SimpleNamespace
import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw
from dropen3.workflows.binary_panel_cache import begin_binary_frame, remember_binary_mask, current_binary_cache
from dropen3.workflows.binary_frames_panel import render_binary_panel, validate_binary_selection
from dropen3.workflows.panel_frame_selection import build_selection, TIME_MODE, FRAME_MODE
from dropen3.workflows.video_frames_panel import video_defaults, save_panel
from dropen3.workflows.wls_panel_cache import PanelError


class Capture:
    def __init__(self): self.position = 0
    def get(self, prop):
        return {cv2.CAP_PROP_POS_FRAMES: self.position, cv2.CAP_PROP_FRAME_COUNT: 240,
                cv2.CAP_PROP_FPS: 30}[prop]


@pytest.fixture(params=['HIS','DROP','SPRAY_IMPACT'])
def session(request):
    mode = request.param
    cap = Capture()
    app = SimpleNamespace(current_mode=mode, video_path='test.avi', ultimo_metodo_selecionado='test',
                          cap_histerese=cap, cap_vel=cap, show_binary_var=SimpleNamespace(get=lambda:False))
    minimum = 1 if mode=='HIS' else 0
    yield app, cap, minimum
    cache = getattr(app,'_binary_panel_cache',None)
    if cache is not None and not cache.closed: cache.close()


def record(session, offsets):
    app, cap, minimum = session
    originals = {}
    for offset in offsets:
        cap.position = offset+1
        mask = np.zeros((120, 240), np.uint8)
        mask[70:110, 150:150+offset%70+1] = 255
        begin_binary_frame(app, cap, minimum)
        remember_binary_mask(app, cap, mask)
        originals[offset+minimum] = mask.copy()
        mask[:] = 127 # scientific/display buffers must not alias disk cache
    return current_binary_cache(app), originals


def test_exact_masks_and_manual_labels(session, monkeypatch, tmp_path):
    app, cap, minimum = session
    offsets = [0,45,90,138,180,210]
    cache, originals = record(session, offsets)
    plan = build_selection(mode=TIME_MODE, initial=minimum, interval=46,
        targets='0, 1.5, 3, 4.6, 6, 7', rows=2, columns=3, reference=minimum,
        fps=30, unit='s', minimum=minimum, total=240)
    seen=[]; draw = ImageDraw.ImageDraw.text
    def spy(self, xy, text, *args, **kwargs):
        seen.append(text); return draw(self,xy,text,*args,**kwargs)
    monkeypatch.setattr(ImageDraw.ImageDraw,'text',spy)
    result = render_binary_panel(cache, plan,(0,120,0,240),show_frame_number=False)
    dest = tmp_path/'panel.png'; save_panel(result,dest)
    assert result.size==(736,248)
    assert [t for t in seen if t.startswith('Target:')]==[f'Target: {t} s' for t in ('0','1.5','3','4.6','6','7')]
    assert not any(t.startswith('Frame:') for t in seen)
    with Image.open(dest) as image:
        pixels=np.asarray(image)
        for pos,i in enumerate(plan.indices):
            y,x=pos//3*128,pos%3*248
            expected=originals[i][70:120,:]
            assert np.array_equal(pixels[y+70:y+120,x:x+240,0],expected)
            assert np.array_equal(cache.read(i),originals[i])
    seen.clear()
    render_binary_panel(cache, plan,(0,120,0,240))
    assert [t for t in seen if t.startswith('Frame:')]==[f'Frame: {i}' for i in plan.indices]


def test_sparse_defaults_and_missing_mask(session):
    app, cap, minimum = session
    cache,_=record(session,[2,7,23,35,100,172])
    values,_,base=video_defaults(app,cache.shape,cache.total,cache.file_fps,available=cache.records)
    plan=build_selection(**values,minimum=base,total=cache.total)
    assert set(plan.indices)<=cache.records.keys()
    missing=build_selection(mode=FRAME_MODE,initial=minimum,interval=1,targets='',rows=1,columns=1,reference=minimum,fps=30,unit='s',minimum=minimum,total=240)
    with pytest.raises(PanelError,match='No binary mask available'): validate_binary_selection(cache,missing)


def test_rewind_and_session_change(session):
    app,cap,minimum=session
    old,_=record(session,[2,3,9]); directory=Path(old.directory.name)
    cap.position=1; begin_binary_frame(app,cap,minimum)
    assert old.closed and not directory.exists()
    with pytest.raises(PanelError,match='No binary masks'): current_binary_cache(app)
    remember_binary_mask(app,cap,np.zeros((120,240),np.uint8))
    assert list(current_binary_cache(app).records)==[minimum]
    app._analyze_session_epoch=1
    with pytest.raises(PanelError,match='No binary frames'): current_binary_cache(app)


def test_cache_failure_does_not_modify_mask(session, monkeypatch):
    import dropen3.workflows.binary_panel_cache as module
    app,cap,minimum=session
    cap.position=1; begin_binary_frame(app,cap,minimum)
    monkeypatch.setattr(module,'MAX_BYTES',1)
    mask=np.zeros((120,240),np.uint8); mask[3,4]=255
    remember_binary_mask(app,cap,mask)
    assert mask[3,4]==255 and mask.sum()==255
    with pytest.raises(PanelError,match='limit'): current_binary_cache(app)


def test_crop_uses_native_binary_dimensions(session):
    app,cap,minimum=session
    cache,_=record(session,[0]); plan=build_selection(mode=FRAME_MODE,initial=minimum,interval=1,targets='',rows=1,columns=1,reference=minimum,fps=30,unit='s',minimum=minimum,total=240)
    with pytest.raises(PanelError): render_binary_panel(cache,plan,(0,121,0,240))
    assert render_binary_panel(cache,plan,(0,100,0,200)).size==(200,100)


def test_corrupt_cached_mask_rejected(session):
    app,cap,minimum=session
    cache,_=record(session,[0])
    (Path(cache.directory.name)/f'{minimum}.png').write_bytes(b'invalid')
    with pytest.raises(PanelError,match='Cannot read binary frame'): cache.read(minimum)


def test_menu_and_recording_hooks_are_wired():
    import ast
    from dropen3.ui.analyze_dropdown import items_for_mode
    root = Path(__file__).resolve().parents[1]/'dropen3'
    for mode in ('HIS','DROP','SPRAY_IMPACT'):
        assert sum(i.kind=='binary_frames' for i in items_for_mode(mode))==1
        assert any(i.kind=='binary_frames' for i in items_for_mode(mode,'binary frames'))
    assert not any(i.kind=='binary_frames' for i in items_for_mode('WCA'))
    tree=ast.parse((root/'ui/layout.py').read_text(encoding='utf8'))
    method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_run_analyze_dropdown_action')
    assert any(isinstance(n,ast.Call) and ast.unparse(n.func)=='open_binary_frames_panel' for n in ast.walk(method))
    for filename,names in [('hysteresis.py',('processar_proximo_frame_wls','processar_proximo_frame_wls_novo')),
                           ('impact.py',('processar_frame_impacto_tres','processar_frame_impacto_quatro','processar_frame_simultaneo'))]:
        tree=ast.parse((root/'workflows'/filename).read_text(encoding='utf8'))
        for name in names:
            method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name)
            calls=[ast.unparse(n.func) for n in ast.walk(method) if isinstance(n,ast.Call)]
            assert calls.count('begin_binary_frame')==calls.count('remember_binary_mask')==1
