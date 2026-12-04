from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from dropen3.workflows.impact_overlay_layers import ALL, OverlayRecorder, overlay_labels
from dropen3.workflows.impact_frame_overlays import remember_impact_overlays, render_impact_overlays
from dropen3.workflows.wls_panel_cache import PanelError


def example(method='DROP_QUARTO'):
    app = SimpleNamespace(video_path='sample.avi', current_mode='DROP', ultimo_metodo_selecionado=method, data={}, _analyze_session_epoch=1)
    raw = np.full((100,160,3), 200, np.uint8)
    annotated = raw.copy(); rec = OverlayRecorder(annotated)
    rec.draw('baseline', 'line', cv2.line, annotated, (0,80),(159,80),(0,255,255),1)
    rec.draw('base_diameter', 'line', cv2.line, annotated, (50,80),(110,80),(0,0,255),2)
    if method == 'DROP_QUARTO':
        rec.draw('envelope_diameter', 'line', cv2.line, annotated, (30,50),(130,50),(255,0,0),2)
    rec.draw('height', 'line', cv2.line, annotated, (80,20),(80,80),(255,0,255),2)
    remember_impact_overlays(app, 0, annotated, rec)
    return app, raw, annotated


@pytest.mark.parametrize('method',['DROP_TERCEIRO','DROP_QUARTO'])
def test_height_preserved_and_independently_hidden(method):
    app, raw, annotated = example(method)
    try:
        assert np.array_equal(render_impact_overlays(app,0,raw,ALL),annotated)
        visible = render_impact_overlays(app,0,raw,{'height'})
        assert tuple(visible[30,80]) == (255,0,255)
        hidden = render_impact_overlays(app,0,raw,ALL-{'height'})
        assert tuple(hidden[30,80]) == (200,200,200)
        assert tuple(hidden[80,60]) == (0,0,255)
    finally: app._impact_frame_overlays.close()


def test_blue_and_red_independent():
    app,raw,_ = example()
    try:
        blue = render_impact_overlays(app,0,raw,{'envelope_diameter'})
        red = render_impact_overlays(app,0,raw,{'base_diameter'})
        assert tuple(blue[50,45]) == (255,0,0)
        assert tuple(blue[80,60]) == (200,200,200)
        assert tuple(red[50,45]) == (200,200,200)
        assert tuple(red[80,60]) == (0,0,255)
        assert np.array_equal(render_impact_overlays(app,0,raw,set()),raw)
    finally: app._impact_frame_overlays.close()


def test_no_fake_height_before_contact():
    app,raw,_ = example()
    try:
        annotated = raw.copy(); rec = OverlayRecorder(annotated)
        remember_impact_overlays(app,1,annotated,rec)
        assert np.array_equal(render_impact_overlays(app,1,raw,{'height','envelope_diameter'}),raw)
    finally: app._impact_frame_overlays.close()


def test_stale_session_or_wrong_frame_rejected():
    app,raw,_ = example()
    try:
        with pytest.raises(PanelError,match='unavailable'): render_impact_overlays(app,1,raw,ALL)
        with pytest.raises(PanelError,match='differs'): render_impact_overlays(app,0,raw+1,ALL)
        app.data={}
        with pytest.raises(PanelError,match='unavailable'): render_impact_overlays(app,0,raw,ALL)
    finally: app._impact_frame_overlays.close()


def test_checkbox_labels():
    assert 'envelope_diameter' in overlay_labels(False)
    assert 'envelope_diameter' in overlay_labels(True)
    assert 'envelope_diameter' not in overlay_labels(False,envelope_only=True)
    assert 'height' in overlay_labels(False,envelope_only=True)


def test_panel_png_matches_visible_geometry(tmp_path):
    from dropen3.workflows.impact_masked_panel import compose_panel
    from PIL import Image
    app,raw,_ = example()
    try:
        bgr = render_impact_overlays(app,0,raw,{'height','envelope_diameter'})
        rgb = cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
        panel = compose_panel([0],iter([(0,rgb)]),(0,100,0,160),(100,160),1,1,1,0,10000,show_frame_number=False)
        path = tmp_path/'panel.png'; panel.save(path)
        with Image.open(path) as exported:
            assert exported.getpixel((45,50)) == (0,0,255)
            assert exported.getpixel((80,65)) == (255,0,255)
            assert exported.getpixel((60,80)) == (200,200,200)
    finally: app._impact_frame_overlays.close()
