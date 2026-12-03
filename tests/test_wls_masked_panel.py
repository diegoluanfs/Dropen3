"""Regression checks for WLS export without starting a scientific analysis."""
from types import SimpleNamespace
import cv2
import numpy as np
import pytest
from dropen3.workflows.wls_panel_cache import (
    METHODS, OVERLAYS, PanelError, remember_wls_panel_frame,
    current_cache, clear_wls_panel_cache, discard_wls_panel_frame,
    draw_overlays, select_indices,
)
from dropen3.workflows.wls_masked_panel import make_panel, save_panel


def host(method):
    return SimpleNamespace(current_mode='HIS',ultimo_metodo_selecionado=method,video_path='sample.mp4')


def sample(app, index=5, roi=(0,0,0,0)):
    raw=np.full((160,320,3),220,np.uint8)
    x,y,w,h=roi
    contour=np.array([[[x+10,y+10]],[[x+80,y+10]],[[x+80,y+50]],[[x+10,y+50]]],np.int32)
    data=dict(fps=10.0,contour=contour,baseline=y+50,left=(x+10,y+50),right=(x+80,y+50),left_angle=70.0,right_angle=80.0,base_diameter=70,diameter_points=((10,30),(80,30)),diameter_roi=roi)
    annotated=raw.copy()
    # Independently reproduce the native drawing order, including ROI-local diameter.
    target=annotated[y:y+h,x:x+w] if w>0 and h>0 else annotated
    cv2.line(target,(10,30),(80,30),(0,0,255),2)
    cv2.drawContours(annotated,[contour],-1,(0,255,0),1)
    cv2.line(annotated,(0,y+50),(320,y+50),(255,0,0),2)
    cv2.line(annotated,(x+10,y+50),(x+80,y+50),(0,255,255),2)
    cv2.putText(annotated,'Diam: 70.0px',(x+10,y+42),cv2.FONT_HERSHEY_SIMPLEX,.5,(0,255,255),1)
    for p,a,sign in [(data['left'],70,1),(data['right'],80,-1)]:
        import math
        cv2.circle(annotated,p,4,(0,255,0),-1)
        cv2.line(annotated,p,(p[0]+sign*int(50*math.cos(math.radians(a))),p[1]-int(50*math.sin(math.radians(a)))),(0,0,255),2)
    remember_wls_panel_frame(app,index,raw,annotated,**data)
    return raw,annotated


@pytest.mark.parametrize('method,roi',[(list(METHODS)[0],(0,0,0,0)),(list(METHODS)[1],(30,20,140,100))])
def test_exact_annotations_and_selective_geometry(method,roi):
    app=host(method)
    try:
        raw,annotated=sample(app,roi=roi); cache=current_cache(app)
        full=(0,160,0,320)
        assert np.array_equal(cache.read(5,full),annotated[:,:,::-1])
        assert np.array_equal(cache.read(5,full,()),raw[:,:,::-1])
        assert np.array_equal(draw_overlays(raw.copy(),cache.records[5],OVERLAYS),annotated)
        selected=cache.read(5,full,('diameter',))
        x,y,_,_=roi
        assert tuple(selected[y+30,x+20])==(255,0,0)
        if x or y: assert tuple(selected[30,20])==(220,220,220)
        assert np.array_equal(cache.read(5,(5,90,7,130)),annotated[5:90,7:130,::-1])
    finally: clear_wls_panel_cache(app)


def test_frame_numbering_time_and_bad_input():
    assert select_indices('1, 5','Frame numbers',0,10)==[1,5]
    assert select_indices('0.1, 0.5','Time (s)',0,10)==[1,5]
    assert select_indices('0, 0.4','Time (s)',1,10)==[1,5]
    for text in ('0','-1','1,1','nan','inf','1,'):
        with pytest.raises(PanelError): select_indices(text,'Frame numbers',0,10)
    with pytest.raises(PanelError): select_indices('nan','Time (s)',1,10)


def test_session_reset_missing_frames_and_home():
    app=host(list(METHODS)[0])
    try:
        sample(app); cache=current_cache(app); app._active_media_view='original'
        cache.require(app,[5])
        with pytest.raises(PanelError): cache.require(app,[6])
        discard_wls_panel_frame(app,5)
        with pytest.raises(PanelError): cache.require(app,[5])
        sample(app); app.ultimo_metodo_selecionado=list(METHODS)[1]
        with pytest.raises(PanelError): cache.require(app,[5])
        sample(app); new=current_cache(app); assert new is not cache
        path=new.path(5,'raw'); assert path.exists(); clear_wls_panel_cache(app); assert not path.exists()
        with pytest.raises(PanelError): new.require(app,[5])
    finally: clear_wls_panel_cache(app)


def test_crop_native_pixels_and_formats(tmp_path):
    app=host(list(METHODS)[1])
    try:
        sample(app); sample(app,6); cache=current_cache(app)
        panel=make_panel(cache,[5,6],(0,160,0,320),OVERLAYS,columns=2,timestamp=False)
        assert panel.size==(648,160)
        assert np.array_equal(np.array(panel)[:,:320],cache.read(5,(0,160,0,320)))
        for suffix in ('.png','.tif','.jpg','.pdf'):
            p=tmp_path/('panel'+suffix); save_panel(panel,p); assert p.stat().st_size>100
        with pytest.raises(PanelError): cache.read(5,(0,200,0,320))
        with pytest.raises(PanelError): make_panel(cache,[5],(0,160,0,320),OVERLAYS,columns=0)
    finally: clear_wls_panel_cache(app)


def test_other_methods_do_not_cache():
    app=host(list(METHODS)[0]); app.current_mode='SPRAY_IMPACT'; sample(app)
    assert not hasattr(app,'_wls_panel_cache')


def test_menu_both_wls_share_one_export():
    from dropen3.ui.analyze_dropdown import items_for_mode
    items=items_for_mode('HIS','masked frames')
    assert len(items)==1 and items[0].kind=='masked_frames'
    assert not items_for_mode('WCA','masked frames')
