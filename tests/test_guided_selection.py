"""Guidance and ROI behavior at the presentation boundary, with no GUI required."""
import ast
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
from PIL import Image

from dropen3.ui import guidance, roi_picker
from dropen3.ui.frame_picker import FramePicker

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def highgui(monkeypatch):
    callbacks, canvases = {}, []
    monkeypatch.setattr(cv2, 'namedWindow', lambda *a: None)
    monkeypatch.setattr(cv2, 'setMouseCallback', lambda name, cb: callbacks.update({name: cb}))
    monkeypatch.setattr(cv2, 'imshow', lambda name, frame: canvases.append(frame.copy()))
    return callbacks, canvases


@pytest.mark.parametrize('instructions', [guidance.BASE_AUTO, guidance.BASE_CONFIRM, guidance.FRAME_SELECT, guidance.ROI, guidance.THREE_POINTS, guidance.BACKGROUND, guidance.REVIEW_FIT])
def test_header_green_and_outside_pixels_and_clicks(highgui, instructions):
    callbacks, canvases = highgui
    owner = SimpleNamespace(winfo_screenwidth=lambda: 800, winfo_screenheight=lambda: 800)
    p = FramePicker(owner, 'selection', instructions)
    image = np.full((1000, 300, 3), (90, 20, 170), np.uint8)
    old = image.copy()
    p.show(image)
    band = canvases[-1][:p.header]
    assert np.any((band[:,:,1] > 150) & (band[:,:,1] > band[:,:,2]))
    x, y, w, h = p.transform.display
    np.testing.assert_array_equal(canvases[-1][p.header+y:p.header+y+h,x:x+w], np.broadcast_to(image[0,0], (h,w,3)))
    points = []
    p.set_callback(lambda event,x,y,flags,param: points.append((x,y)))
    callbacks['selection'](cv2.EVENT_LBUTTONDOWN, 15, 15, 0, None)
    assert points == []
    px, py = x+w//2, y+h//2
    callbacks['selection'](cv2.EVENT_LBUTTONDOWN, px, p.header+py, 0, None)
    p._flush_ui_events()
    assert points == [p.transform.pixel(px,py)]
    callbacks['selection'](cv2.EVENT_MOUSEWHEEL, px, p.header+py, 120<<16, None)
    p._flush_ui_events()
    callbacks['selection'](cv2.EVENT_LBUTTONDOWN, px, p.header+py, 0, None)
    p._flush_ui_events()
    assert max(abs(a-b) for a,b in zip(points[-1],points[0])) <= 1
    np.testing.assert_array_equal(image,old)


@pytest.mark.parametrize('start,end,box', [((5,8),(20,30),(5,8,15,22)),((20,30),(5,8),(5,8,15,22)),((5,8),(5,30),(0,0,0,0))])
def test_roi_box(start,end,box):
    assert roi_picker.roi_box(start,end) == box


@pytest.mark.parametrize('key,expected', [(13,(7,9,23,31)),(32,(7,9,23,31)),(27,(0,0,0,0))])
def test_roi_selection_returns_original_coordinates_and_untouched_input(monkeypatch,key,expected):
    image = np.zeros((70,90,3), np.uint8)
    instances=[]
    class FakePicker:
        def __init__(self, owner, title, instructions): instances.append(self); self.closed=False; self.frames=[]
        def set_callback(self, callback, **kwargs): self.cb=callback; assert kwargs['clip_drag']
        def set_status(self, status): self.status=status
        def show(self, frame): self.frames.append(frame.copy())
        def wait_key(self):
            for event,x,y in ((cv2.EVENT_LBUTTONDOWN,30,40),(cv2.EVENT_MOUSEMOVE,7,9),(cv2.EVENT_LBUTTONUP,7,9)):
                self.cb(event,x,y,0,None)
            return key
        def close(self): self.closed=True
    monkeypatch.setattr(roi_picker,'FramePicker',FakePicker)
    assert roi_picker.select_guided_roi(None,'ROI',image)==expected
    assert instances[0].closed and np.any(instances[0].frames[-1])
    assert not np.any(image)


def test_guidance_can_fit_minimum_preview():
    for instructions in (guidance.BASE_AUTO,guidance.BASE_CONFIRM,guidance.ROI,guidance.THREE_POINTS):
        assert 0 < guidance.guidance_height(200,instructions,200) <= 160


def test_every_active_analysis_method_has_guided_selection():
    methods={'static':{'run_analise_normal','run_analise_avancada','run_manual_analysis','select_three_points'},'hysteresis':{'run_histerese_wls','run_histerese_wls_primeiro_frame'},'impact':{'run_analise_impacto_tres','run_drop_impact_analysis','run_spray_and_impact_analysis','selecionar_chao_manual'},'segmentation':{'fitting'}}
    for module,names in methods.items():
        tree=ast.parse((ROOT/f'dropen3/workflows/{module}.py').read_text(encoding="utf-8"))
        found=set()
        for node in ast.walk(tree):
            if not isinstance(node,ast.FunctionDef) or node.name not in names:continue
            calls=[n for n in ast.walk(node) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('FramePicker','select_guided_roi','select_video_setup')]
            assert calls and all(len(n.args)>=3 or (isinstance(n.func,ast.Name) and n.func.id=="select_video_setup") for n in calls),node.name
            found.add(node.name)
        assert found==names


def test_windows_icon_multiresolution_and_packaged():
    asset=ROOT/'dropen3/assets/dropen3.ico'
    with Image.open(asset) as icon:
        assert {(16,16),(32,32),(48,48),(256,256)} <= icon.ico.sizes()
        large=icon.ico.getimage((256,256)).convert('RGBA')
        assert large.getchannel('A').getextrema()==(0,255)
    import tomllib
    assert 'assets/dropen3.ico' in tomllib.loads((ROOT/'pyproject.toml').read_text(encoding="utf-8"))['tool']['setuptools']['package-data']['dropen3']
    script=(ROOT/'packaging/windows/build_windows.ps1').read_text(encoding="utf-8")
    assert 'dropen3/assets/dropen3.ico' in script and "'--icon',$iconPath" in script
    assert '/win32icon:$iconPath' in script and '${iconPath};dropen3/assets' in script
