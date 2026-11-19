"""Regression tests for mode-specific file selection and media validation."""
import importlib.util
import sys
import types
from pathlib import Path

import cv2
import numpy as np
import pytest

from dropen3.workflows.media_types import media_kind, required_media_kind, media_filetypes, select_media_title


@pytest.mark.parametrize('mode,kind', [('WCA','image'), ('HIS','video'), ('DROP','video'), ('SPRAY_IMPACT','video'), (None,None)])
def test_mode_policy(mode, kind):
    assert required_media_kind(mode) == kind
    filters = media_filetypes(kind)
    assert [entry[0] for entry in filters] == ({'image':['Images'], 'video':['Videos']}.get(kind,['Videos','Images']))
    assert all('*.*' not in pattern for _, pattern in filters)
    assert select_media_title(kind) == {'image':'Select Image','video':'Select Video'}.get(kind,'Select Media')


@pytest.mark.parametrize('path,kind', [('drop.JPG','image'), ('drop.JPEG','image'), ('drop.PNG','image'), ('drop.bmp','image'), ('drop.MP4','video'), ('drop.AVI','video'), ('drop.MKV','video'), ('drop.MOV','video'), ('drop.exe',None), (None,None), (True,None)])
def test_media_kind(path, kind):
    assert media_kind(path) == kind


@pytest.fixture
def harness(monkeypatch):
    if 'customtkinter' not in sys.modules and importlib.util.find_spec('customtkinter') is None:
        fake = types.ModuleType('customtkinter')
        fake.CTk = type('CTk', (object,), {})
        fake.set_appearance_mode = lambda *_: None
        fake.set_default_color_theme = lambda *_: None
        monkeypatch.setitem(sys.modules, 'customtkinter', fake)
    from dropen3.workflows import media
    from dropen3.ui.actions import ActionsMixin
    calls = {'dialogs': [], 'warnings': [], 'errors': [], 'reuse': [], 'stops': [], 'frames': [], 'status': []}
    choices = []
    def dialog(**kwargs):
        calls['dialogs'].append(kwargs)
        return choices.pop(0) if choices else ''
    monkeypatch.setattr(media.filedialog, 'askopenfilename', dialog)
    monkeypatch.setattr(media.messagebox, 'showwarning', lambda *args: calls['warnings'].append(args))
    monkeypatch.setattr(media.messagebox, 'showerror', lambda *args: calls['errors'].append(args))
    monkeypatch.setattr(media.messagebox, 'askyesno', lambda *args: calls['reuse'].append(args) or True)
    class App(media.MediaMixin, ActionsMixin):
        def __init__(self):
            self.current_mode = None
            self.video_path = None
            self.cap = self.cap_vel = self.cap_histerese = None
            self.img_result_original = None
            self.current_frame_idx = 0
            self.total_frames = 0
            self.analysis_active = self.vel_active = False
            self.ultimo_metodo_selecionado = None
            self.lbl_status = types.SimpleNamespace(configure=lambda **kw: calls['status'].append(kw))
            self.canvas_view = types.SimpleNamespace(configure=lambda **kw: None, image=None)
            self.pan_x_var = self.pan_y_var = types.SimpleNamespace(set=lambda value: None)
            self.tree = types.SimpleNamespace(get_children=lambda: [])
        def stop_video(self): calls['stops'].append(True)
        def hide_zoom_window(self): pass
        def display_frame(self, frame):
            self.img_result_original = frame
            calls['frames'].append(frame)
    return App(), calls, choices


@pytest.mark.parametrize('mode,required', [('WCA','image'),('HIS','video'),('DROP','video'),('SPRAY_IMPACT','video'),(None,None)])
def test_toolbar_dialog_and_cancel(harness, mode, required):
    app,calls,_ = harness
    app.current_mode = mode
    app.video_path = 'unchanged.avi'
    app.load_media()
    assert calls['dialogs'] == [{'title':select_media_title(required),'filetypes':media_filetypes(required)}]
    assert app.video_path == 'unchanged.avi' and not calls['stops']


@pytest.mark.parametrize('mode,wrong', [('WCA','wrong.mp4'),('HIS','wrong.png'),('DROP','wrong.jpg'),('SPRAY_IMPACT','wrong.bmp')])
def test_toolbar_rejects_manually_entered_wrong_extension(harness, mode, wrong):
    app,calls,choices = harness
    app.current_mode = mode
    app.video_path = 'previous.avi'
    original = app.img_result_original = object()
    choices.append(wrong)
    app.load_media()
    assert calls['warnings'] and not calls['stops']
    assert app.video_path == 'previous.avi' and app.img_result_original is original


@pytest.mark.parametrize('is_video,old,wrong', [(False,'old.avi','new.mp4'),(True,'old.png','new.jpg')])
def test_method_does_not_offer_incompatible_loaded_media(harness,is_video,old,wrong):
    app,calls,choices = harness
    app.video_path = old
    choices.append(wrong)
    assert app.get_or_load_media(is_video=is_video) is None
    assert not calls['reuse'] and calls['warnings']
    assert calls['dialogs'][0]['filetypes'] == media_filetypes('video' if is_video else 'image')
    assert app.video_path == old


def test_valid_image_load_and_reuse(harness,tmp_path):
    app,calls,choices = harness
    path = str(tmp_path/'drop.png')
    expected = np.full((12,16,3), 123, dtype=np.uint8)
    assert cv2.imwrite(path, expected)
    app.current_mode = 'WCA'
    choices.append(path)
    app.load_media()
    assert app.video_path == path and app.cap is None and calls['stops']
    np.testing.assert_array_equal(app.img_result_original, expected)
    assert app.get_or_load_media(is_video=False) == path
    assert len(calls['dialogs']) == 1 and len(calls['reuse']) == 1


@pytest.mark.parametrize('name', ['broken.png','broken.mp4'])
def test_invalid_content_does_not_replace_previous_media(harness,tmp_path,name):
    app,calls,choices = harness
    path = tmp_path/name
    path.write_bytes(b'not valid media')
    app.video_path = 'previous.png'
    choices.append(str(path))
    app.load_media()
    assert calls['errors'] and not calls['stops'] and app.video_path == 'previous.png'


def test_renamed_image_is_not_a_video(harness,tmp_path):
    app,calls,choices = harness
    image = tmp_path/'actual.png'
    assert cv2.imwrite(str(image), np.zeros((12,16,3),dtype=np.uint8))
    fake_video = tmp_path/'renamed.mp4'
    image.rename(fake_video)
    app.current_mode = 'HIS'
    choices.append(str(fake_video))
    assert app.get_or_load_media(is_video=True) is None
    assert calls['warnings'] and app.video_path is None


def test_valid_video_is_accepted_and_probe_is_released(harness,tmp_path):
    app,calls,choices = harness
    path = str(tmp_path/'sample.avi')
    writer = cv2.VideoWriter(path,cv2.VideoWriter_fourcc(*'MJPG'),5,(32,24))
    if not writer.isOpened():
        writer.release()
        pytest.skip('MJPG video writer unavailable on this platform')
    try:
        for i in range(3): writer.write(np.full((24,32,3),i*50,dtype=np.uint8))
    finally:
        writer.release()
    app.current_mode = 'DROP'
    choices.append(path)
    assert app.get_or_load_media(is_video=True) == path
    assert app.get_or_load_media(is_video=True) == path
    choices.append(path)
    app.load_media()
    try:
        assert app.video_path == path and app.total_frames == 3
        assert app.current_frame_idx == 0 and len(calls['frames']) == 1
    finally:
        if app.cap is not None: app.cap.release()


@pytest.mark.parametrize('mode,path,method', [('WCA','old.mp4','WCA_NORMAL'),('HIS','old.png','WCA_WLS_DINAMICO'),('DROP','old.bmp','DROP_TERCEIRO'),('SPRAY_IMPACT','old.jpg','SPRAY_IMPACT')])
def test_start_and_restart_do_not_use_incompatible_media(harness,mode,path,method):
    app,calls,_ = harness
    app.current_mode=mode
    app.video_path=path
    app.ultimo_metodo_selecionado=method
    app.start_analysis()
    app.restart_video()
    assert not app.analysis_active and not app.vel_active
    assert len(calls['warnings']) == 2
    assert app.video_path == path
