"""Spray export is lossless, session-safe and independent of Method 4."""
from types import SimpleNamespace
from pathlib import Path

import cv2
import numpy as np
import pytest

from dropen3.workflows.spray_panel_cache import (
    SprayPanelError, clear_spray_panel_cache, current_spray_panel_cache,
    remember_spray_panel_frame, validate_spray_request,
)


@pytest.fixture
def app():
    a = SimpleNamespace(current_mode='SPRAY_IMPACT', video_path='source.mp4', data={}, _analyze_session_epoch=1)
    yield a
    clear_spray_panel_cache(a)


def sample():
    image = np.full((160, 240, 3), 255, np.uint8)
    cv2.line(image, (0, 78), (239, 82), (0, 255, 255), 2)
    cv2.ellipse(image, (120, 62), (45, 15), 0, 0, 360, (0, 255, 0), 2)
    cv2.circle(image, (24, 35), 4, (0, 255, 0), 1)
    cv2.circle(image, (50, 120), 5, (0, 0, 255), 2)
    cv2.circle(image, (185, 145), 6, (0, 0, 255), 2)
    cv2.polylines(image, [np.array([[110,80],[50,125],[185,150]], np.int32)], True, (255,0,255), 2)
    return image


def test_all_overlays_preserved_losslessly(app):
    frame = sample()
    remember_spray_panel_frame(app, 0, frame)
    cache = current_spray_panel_cache(app)
    frame_before = frame.copy()
    frame[:] = 0
    actual = cache.read(0, (0, 160, 0, 240))
    assert np.array_equal(actual, cv2.cvtColor(frame_before, cv2.COLOR_BGR2RGB))
    assert np.any(np.all(actual[90:] == (255,0,0), axis=2))
    assert np.any(np.all(actual[90:] == (255,0,255), axis=2))


def test_requested_indices_and_explicit_roi(app):
    frame = sample()
    remember_spray_panel_frame(app, 0, frame)
    remember_spray_panel_frame(app, 2, frame)
    cache = current_spray_panel_cache(app)
    assert validate_spray_request(app, cache, 0, [0, .2], 10000, (0,160,0,240)) == [0,2]
    assert np.array_equal(cache.read(2, (90,160,10,230)), cv2.cvtColor(frame[90:160,10:230], cv2.COLOR_BGR2RGB))
    with pytest.raises(SprayPanelError, match='outside'):
        validate_spray_request(app, cache, 0, [0], 10000, (0,161,0,240))


def test_missing_frame_refuses_partial_panel(app):
    remember_spray_panel_frame(app, 0, sample())
    cache = current_spray_panel_cache(app)
    with pytest.raises(SprayPanelError, match='not available'):
        validate_spray_request(app, cache, 0, [0, .1], 10000, (0,160,0,240))


def test_home_navigation_does_not_invalidate(app):
    remember_spray_panel_frame(app, 0, sample())
    cache = current_spray_panel_cache(app)
    app._active_media_view = 'original'
    app._original_frame_idx = 42
    assert current_spray_panel_cache(app) is cache


def test_restart_and_new_session_discard_old_frames(app):
    remember_spray_panel_frame(app, 0, sample())
    remember_spray_panel_frame(app, 2, sample())
    old = current_spray_panel_cache(app)
    directory = Path(old.directory.name)
    app.data = {}
    with pytest.raises(SprayPanelError):
        current_spray_panel_cache(app)
    remember_spray_panel_frame(app, 0, sample())
    new = current_spray_panel_cache(app)
    assert new is not old
    assert not directory.exists()
    with pytest.raises(SprayPanelError):
        old.require(app, [0])
    with pytest.raises(SprayPanelError):
        new.require(app, [2])


def test_non_spray_does_not_cache(app):
    app.current_mode = 'DROP'
    remember_spray_panel_frame(app, 0, sample())
    assert getattr(app, '_spray_panel_cache', None) is None


def test_reset_cleans_files(app):
    remember_spray_panel_frame(app, 0, sample())
    directory = Path(current_spray_panel_cache(app).directory.name)
    clear_spray_panel_cache(app)
    assert not directory.exists()
    with pytest.raises(SprayPanelError):
        current_spray_panel_cache(app)
