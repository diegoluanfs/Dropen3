"""Regression coverage for impact panel selection and native-resolution export."""
from types import SimpleNamespace
import numpy as np
import pytest
from PIL import Image, ImageDraw
from dropen3.workflows.impact_masked_panel import (frame_sequence,target_ms,compose_panel,PanelError,spray_tiles,save_panel)
from dropen3.workflows.spray_panel_cache import remember_spray_panel_frame,current_spray_panel_cache,clear_spray_panel_cache,SprayPanelError


@pytest.mark.parametrize('args,expected', [((26,3,1,10),[26,36,46]),((26,2,1,10),[26,36]),((0,2,3,10),[0,10,20,30,40,50])])
def test_sequence(args,expected):
    assert frame_sequence(*args)==expected

@pytest.mark.parametrize('args',[(-1,1,1,10),(0,0,1,10),(0,1,0,10),(0,1,1,0),(0,1,7,1),(0,11,6,1),(0,1,1,'1.2'),('',1,1,1),(2147483648,1,1,1)])
def test_invalid_sequence(args):
    with pytest.raises(PanelError): frame_sequence(*args)

@pytest.mark.parametrize('fps',[0,-1,float('nan'),float('inf')])
def test_invalid_fps(fps):
    with pytest.raises(PanelError): target_ms(26,20,fps)


def test_acquisition_time_not_playback_fps():
    assert target_ms(26,20,10000)==pytest.approx(.6)
    assert target_ms(36,26,10000)==pytest.approx(1.)
    assert target_ms(46,26,10000)==pytest.approx(2.)
    assert target_ms(20,26,10000)==pytest.approx(-.6)


def images(ids):
    for index in ids: yield index,np.full((160,320,3),index,dtype=np.uint8)


def test_grid_exact_labels_and_native_dimensions(monkeypatch):
    ids=frame_sequence(26,2,3,10); calls=[]
    old=ImageDraw.ImageDraw.text
    def spy(self,xy,text,*args,**kwargs):
        calls.append(text); return old(self,xy,text,*args,**kwargs)
    monkeypatch.setattr(ImageDraw.ImageDraw,'text',spy)
    panel=compose_panel(ids,images(ids),(0,160,0,320),(160,320),100,2,3,26,10000)
    assert panel.size==(976,328)
    assert calls==[s for i in ids for s in (f'Target: {(i-26)/10000*1000:.9g} ms',f'Frame: {i}')]
    pixels=np.array(panel)
    for pos,index in enumerate(ids):
        x=(pos%3)*328; y=(pos//3)*168
        tile=pixels[y:y+160,x:x+320]
        assert np.all(tile[-30:]==index)
        assert np.any(np.all(tile==(102,102,102),axis=2))
        assert np.any(np.all(tile==(255,255,255),axis=2))

@pytest.mark.parametrize('supplied',[[26],[26,46],[26,36,46]])
def test_missing_wrong_or_extra_frames_rejected(supplied):
    with pytest.raises(PanelError): compose_panel([26,36],images(supplied),(0,160,0,320),(160,320),100,2,1,26,10000)


def test_generator_closed_after_invalid_tile():
    closed=[]
    def tiles():
        try: yield 26,np.zeros((20,20,3),np.uint8)
        finally: closed.append(True)
    with pytest.raises(PanelError): compose_panel([26],tiles(),(0,160,0,320),(160,320),100,1,1,26,10000)
    assert closed==[True]


def test_out_of_bounds_frame_crop_and_panel_size():
    for args in [([100],(0,160,0,320),(160,320),100,1,1),([26],(0,161,0,320),(160,320),100,1,1),([26,36],(0,16000,0,16000),(16000,16000),100,2,1)]:
        ids,roi,shape,total,rows,cols=args
        with pytest.raises(PanelError): compose_panel(ids,images(ids),roi,shape,total,rows,cols,26,10000)


def test_spray_keeps_marks_below_baseline_and_refuses_missing():
    app=SimpleNamespace(current_mode='SPRAY_IMPACT',video_path='clip.mp4',data={},_analyze_session_epoch=1)
    raw=np.full((160,320,3),200,np.uint8); raw[120:140,100:130]=(255,0,255)
    try:
        remember_spray_panel_frame(app,26,raw)
        cache=current_spray_panel_cache(app); roi=(0,160,0,320)
        panel=compose_panel([26],spray_tiles(app,cache,[26],roi),roi,cache.shape,100,1,1,26,10000)
        assert np.all(np.array(panel)[120:140,100:130]==(255,0,255))
        with pytest.raises(SprayPanelError): list(spray_tiles(app,cache,[36],roi))
        app._analyze_session_epoch+=1
        with pytest.raises(SprayPanelError): list(spray_tiles(app,cache,[26],roi))
    finally: clear_spray_panel_cache(app)

@pytest.mark.parametrize('ext',['png','tiff','jpg','pdf'])
def test_export_formats(tmp_path,ext):
    panel=compose_panel([26],images([26]),(0,160,0,320),(160,320),100,1,1,26,10000)
    path=tmp_path/f'panel.{ext}'; save_panel(panel,path); assert path.stat().st_size>0
    if ext!='pdf':
        with Image.open(path) as img: assert img.size==(320,160)
