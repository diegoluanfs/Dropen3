"""Export overlay replay, original data isolation and cache regressions."""
from types import SimpleNamespace
import cv2
import numpy as np
import pytest
from dropen3.workflows.impact_overlay_layers import (ALL, OverlayRecorder, overlay_labels,
    read_spray_layers, store_spray_layers, sidecar, PanelError)
from dropen3.workflows.spray_panel_cache import (remember_spray_panel_frame,
    current_spray_panel_cache, clear_spray_panel_cache, SprayPanelError)
from dropen3.workflows.impact_masked_panel import compose_panel, spray_tiles


def synthetic():
    rng=np.random.default_rng(4)
    raw=rng.integers(150,235,(160,320,3),dtype=np.uint8)
    frame=raw.copy(); rec=OverlayRecorder(frame)
    rec.draw('baseline','line',cv2.line,frame,(0,80),(319,80),(0,255,255),2)
    hull=np.array([[[90,80]],[[100,40]],[[160,25]],[[210,60]],[[220,80]]],np.int32)
    rec.draw('contour','drawContours',cv2.drawContours,frame,[hull],-1,(0,255,0),2)
    rec.draw('base_diameter','line',cv2.line,frame,(90,80),(220,80),(0,0,255),3)
    rec.draw('envelope_diameter','line',cv2.line,frame,(90,45),(220,45),(255,0,0),2)
    rec.draw('height','line',cv2.line,frame,(160,25),(160,80),(255,0,255),2)
    rec.draw('secondary_above','circle',cv2.circle,frame,(50,30),5,(0,255,0),1)
    rec.draw('secondary_below','circle',cv2.circle,frame,(130,120),9,(0,0,255),1)
    rec.draw('secondary_centers','circle',cv2.circle,frame,(130,120),1,(255,0,0),-1)
    rec.draw('spray_hull','polylines',cv2.polylines,frame,[np.array([[80,105],[180,100],[150,150]],np.int32)],isClosed=True,color=(255,0,255),thickness=2)
    rec.draw('spray_cone','line',cv2.line,frame,(100,80),(80,150),(255,0,255),2)
    rec.draw('spray_angles','ellipse',cv2.ellipse,frame,(100,80),(20,20),0,0,60,(0,255,255),2)
    rec.draw('preimpact_ellipse','ellipse',cv2.ellipse,frame,((160.,40.),(50.,20.),5.),(255,0,0),2)
    rec.draw('primary_centroid','circle',cv2.circle,frame,(160,40),3,(0,255,0),-1)
    rec.draw('other','putText',cv2.putText,frame,'A',(230,120),cv2.FONT_HERSHEY_SIMPLEX,.6,(0,0,0),1,cv2.LINE_AA)
    return raw,frame,rec


def test_all_and_none_exact():
    raw,frame,rec=synthetic(); before=frame.copy()
    assert np.array_equal(rec.render(frame,ALL),frame)
    assert np.array_equal(rec.render(frame,set()),raw)
    assert np.array_equal(frame,before)


@pytest.mark.parametrize('category',sorted(ALL))
def test_each_overlay_independently(category):
    raw,frame,rec=synthetic()
    out=rec.render(frame,{category})
    assert not np.array_equal(raw,out)
    assert not np.array_equal(frame,out)
    # The full original stays untouched, including overlapping line pixels.
    assert np.array_equal(rec.render(frame,ALL),frame)


def test_overlap_and_antialias():
    raw=np.full((80,100,3),210,np.uint8); image=raw.copy(); rec=OverlayRecorder(image)
    rec.draw('baseline','line',cv2.line,image,(10,40),(90,40),(0,255,255),4,cv2.LINE_AA)
    rec.draw('base_diameter','line',cv2.line,image,(30,40),(60,40),(0,0,255),2,cv2.LINE_AA)
    expected=raw.copy(); cv2.line(expected,(10,40),(90,40),(0,255,255),4,cv2.LINE_AA)
    assert np.array_equal(rec.render(image,{'baseline'}),expected)
    expected=raw.copy(); cv2.line(expected,(30,40),(60,40),(0,0,255),2,cv2.LINE_AA)
    assert np.array_equal(rec.render(image,{'base_diameter'}),expected)


def test_contour_arguments_snapshot():
    raw=np.zeros((40,40,3),np.uint8); image=raw.copy(); rec=OverlayRecorder(image)
    points=np.array([[[1,1]],[[10,1]],[[1,10]]],np.int32)
    rec.draw('contour','drawContours',cv2.drawContours,image,[points],-1,(255,255,255),1)
    points[:]=30
    assert np.array_equal(rec.render(image,{'contour'}),image)


def test_unrecorded_change_is_not_silently_removed():
    raw,frame,rec=synthetic(); frame[150,300]=0
    with pytest.raises(PanelError,match='do not reproduce'): rec.render(frame,{'baseline'})
    assert np.array_equal(rec.render(frame,ALL),frame)


def test_mode_specific_controls():
    assert 'secondary_below' not in overlay_labels(False)
    assert 'secondary_below' in overlay_labels(True)
    assert 'baseline' in overlay_labels(False)
    assert 'height' in overlay_labels(True)


def app(): return SimpleNamespace(current_mode='SPRAY_IMPACT',video_path='clip.mp4',data={},_analyze_session_epoch=1)


def test_spray_sidecar_roundtrip_and_crop():
    owner=app(); raw,frame,rec=synthetic()
    try:
        remember_spray_panel_frame(owner,26,frame); cache=current_spray_panel_cache(owner)
        store_spray_layers(owner,26,frame,rec)
        assert sidecar(cache,26).exists()
        crop=(20,150,40,250)
        out=read_spray_layers(cache,26,crop,{'secondary_below','spray_hull'})
        expected=cv2.cvtColor(rec.render(frame,{'secondary_below','spray_hull'})[20:150,40:250],cv2.COLOR_BGR2RGB)
        assert np.array_equal(out,expected)
        # All overlays still use the exact lossless original annotated PNG.
        assert np.array_equal(read_spray_layers(cache,26,crop,ALL),cache.read(26,crop))
        assert np.array_equal(read_spray_layers(cache,26,crop,set()),cv2.cvtColor(raw[20:150,40:250],cv2.COLOR_BGR2RGB))
        panel=compose_panel([26],spray_tiles(owner,cache,[26],crop,{'secondary_below'}),crop,cache.shape,100,1,1,26,10000)
        assert panel.size==(210,130)
        owner._analyze_session_epoch+=1
        with pytest.raises(SprayPanelError): list(spray_tiles(owner,cache,[26],crop,set()))
        filename=sidecar(cache,26)
    finally: clear_spray_panel_cache(owner)
    assert not filename.exists()


def test_old_spray_cache_all_on_still_works_but_partial_requires_reanalysis():
    owner=app(); raw,frame,rec=synthetic()
    try:
        remember_spray_panel_frame(owner,26,frame); cache=current_spray_panel_cache(owner)
        roi=(0,160,0,320)
        assert np.array_equal(read_spray_layers(cache,26,roi,ALL),cache.read(26,roi))
        with pytest.raises(PanelError,match='Run Spray'): read_spray_layers(cache,26,roi,{'height'})
    finally: clear_spray_panel_cache(owner)


def test_bad_sidecar_fails_without_changing_annotated_png():
    owner=app(); raw,frame,rec=synthetic()
    try:
        remember_spray_panel_frame(owner,26,frame); cache=current_spray_panel_cache(owner)
        store_spray_layers(owner,26,frame,rec)
        sidecar(cache,26).write_bytes(b'bad zip')
        with pytest.raises(PanelError,match='Restart'): read_spray_layers(cache,26,(0,160,0,320),set())
        assert np.array_equal(cache.read(26,(0,160,0,320)),cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
    finally: clear_spray_panel_cache(owner)
