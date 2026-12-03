"""In-tile labels, exact native pixels and correct WLS times."""
from types import SimpleNamespace
import numpy as np
import pytest
from PIL import Image, ImageDraw
from dropen3.workflows.wls_masked_panel import draw_info_badge, make_panel, save_panel
from dropen3.workflows.wls_panel_cache import PanelError


@pytest.mark.parametrize('size', [(1024,768), (320,160), (160,96), (90,64)])
def test_badge_fits_and_preserves_source(size):
    raw = Image.new('RGB', size, (180,190,200))
    before = np.array(raw)
    tile = draw_info_badge(raw, ['Target: 0.2 s', 'Frame: 26'])
    result = np.array(tile)
    assert tile.size == size
    assert np.array_equal(np.array(raw), before)
    assert np.any(np.all(result == (102,102,102), axis=2))
    assert np.any(np.all(result == (255,255,255), axis=2))
    changed = np.any(result != before, axis=2)
    assert not changed[0,:].any() and not changed[-1,:].any()
    assert not changed[:,0].any() and not changed[:,-1].any()
    assert np.array_equal(result[-2:,:], before[-2:,:])


def test_tiny_crop_reports_error_instead_of_clipping():
    with pytest.raises(PanelError, match='Crop is too small'):
        draw_info_badge(Image.new('RGB',(25,15)), ['Target: 0.2 s', 'Frame: 26'])


def test_no_labels_preserves_native_image():
    raw = Image.new('RGB',(25,15), (1,2,3))
    assert np.array_equal(np.array(draw_info_badge(raw,[])), np.array(raw))


@pytest.mark.parametrize('fps,reference,expected', [(30.,0,'Target: 0.866666667 s'),(10000.,0,'Target: 0.0026 s'),(10.,20,'Target: 0.6 s')])
def test_timestamp_and_optional_angles_inside_tile(monkeypatch, fps, reference, expected):
    raw = np.full((180,360,3), 210, dtype=np.uint8)
    cache = SimpleNamespace(shape=(180,360), records={26:dict(fps=fps,left_angle=None,right_angle=81.5)},
        read=lambda i, roi, overlays: raw[roi[0]:roi[1],roi[2]:roi[3]])
    calls=[]
    original=ImageDraw.ImageDraw.text
    def spy(self, xy, text, *args, **kwargs):
        calls.append((xy,text,kwargs['fill']))
        return original(self,xy,text,*args,**kwargs)
    monkeypatch.setattr(ImageDraw.ImageDraw,'text',spy)
    panel=make_panel(cache,[26],(10,170,20,340),(),reference=reference,columns=1,rows=1,angles=True)
    assert panel.size==(320,160)
    assert [text for _,text,_ in calls]==[expected,'Frame: 26','L: N/A | R: 81.50°']
    assert all(0<=x<320 and 0<=y<160 and fill==(255,255,255) for (x,y),_,fill in calls)
    assert np.all(raw==210)
    assert np.all(np.array(panel)[-20:]==210)


def test_saved_png_retains_exact_badge_and_dimensions(tmp_path):
    raw=Image.new('RGB',(320,160),(220,220,220))
    panel=draw_info_badge(raw,['Target: 1.2 s','Frame: 36'])
    path=tmp_path/'badge.png'
    save_panel(panel,path)
    with Image.open(path) as saved:
        assert saved.size==raw.size
        assert np.array_equal(np.array(saved),np.array(panel))
