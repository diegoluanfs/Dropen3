from types import SimpleNamespace
import numpy as np
import pytest
from PIL import ImageDraw
from dropen3.workflows.panel_frame_selection import build_selection, TIME_MODE, FRAME_MODE
from dropen3.workflows.wls_masked_panel import make_panel
from dropen3.workflows.impact_masked_panel import compose_panel
from dropen3.workflows.video_frames_panel import render_video_panel

@pytest.mark.parametrize('mode',[TIME_MODE,FRAME_MODE])
@pytest.mark.parametrize('method',['wls','impact','video'])
@pytest.mark.parametrize('visible',[True,False])
def test_export_frame_number(mode, method, visible, monkeypatch, tmp_path):
    minimum = int(method=='wls'); shape=(180,320); roi=(0,180,0,320)
    plan=build_selection(mode=mode,initial=minimum,interval=2,targets='0.05, 0.2',rows=1,columns=2,reference=minimum,fps=30,unit='s',minimum=minimum,total=12)
    ids=plan.indices
    def raw(i): return np.full((*shape,3),30+i,np.uint8)
    seen=[]; draw=ImageDraw.ImageDraw.text
    def spy(self,xy,text,*args,**kwargs):
        seen.append(text); return draw(self,xy,text,*args,**kwargs)
    monkeypatch.setattr(ImageDraw.ImageDraw,'text',spy)
    if method=='wls':
        cache=SimpleNamespace(shape=shape,records={i:dict(fps=30,left_angle=50,right_angle=60) for i in ids},read=lambda i,*a:raw(i))
        panel=make_panel(cache,ids,roi,(),rows=1,columns=2,selection=plan,angles=True,show_frame_number=visible)
        assert len([s for s in seen if s.startswith('L:')])==2
    elif method=='impact':
        panel=compose_panel(ids,((i,raw(i)) for i in ids),roi,shape,12,1,2,minimum,30,selection=plan,show_frame_number=visible)
    else:
        import cv2
        path=tmp_path/'frames.avi'; writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'MJPG'),30,(320,180))
        if not writer.isOpened(): pytest.skip('MJPG unavailable')
        try:
            for i in range(12): writer.write(raw(i))
        finally: writer.release()
        panel=render_video_panel(path,plan,roi,shape,12,minimum,show_frame_number=visible)
    assert panel.size==(648,180)
    assert [s for s in seen if s.startswith('Frame:')]==([f'Frame: {i}' for i in ids] if visible else [])
    assert [s for s in seen if s.startswith('Target:')]==[f.labels()[0] for f in plan.frames]
    assert [s for s in seen if s.startswith('Actual:')]==[s for f in plan.frames for s in f.labels() if s.startswith('Actual:')]
    if method=='video':
        cap=cv2.VideoCapture(str(path))
        try:
            assert cap.set(cv2.CAP_PROP_POS_FRAMES,ids[0]-minimum)
            ok, decoded=cap.read()
            assert ok
            expected=tuple(int(x) for x in decoded[160,300,::-1])
        finally:
            cap.release()
    else:
        expected=(30+ids[0],)*3
    assert panel.getpixel((300,160))==expected
