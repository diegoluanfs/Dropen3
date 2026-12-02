"""The Home Start/Pause/Restart state machine does not affect Analysis Home."""

from __future__ import annotations

import numpy as np
import cv2

from test_dual_home_context import DualView, make_video


def advance_timer(view):
    """Run exactly the pending Tk callback from the fake mainloop."""
    token = view._original_after_id
    assert token is not None, 'Playback stopped before expected timer callback'
    _delay, callback = view.scheduled[token - 1]
    callback()


def advance_to_end(view):
    for _ in range(30):
        if not view._original_playing:
            break
        advance_timer(view)
    else:
        raise AssertionError('Original video did not reach end')


def test_play_pause_resume_end_and_click_restart(tmp_path):
    view = DualView()
    path = make_video(tmp_path / 'source.avi')
    view.video_path = path
    view.show_source_home_view()
    assert view.btn_play.last['text'] == 'START'
    assert view._original_frame_idx == 0

    view._toggle_original_playback()
    assert view.btn_play.last['text'] == 'PAUSE'
    assert view._original_playing
    assert view._original_frame_idx == 1
    pending = view._original_after_id

    view._toggle_original_playback()
    assert view.btn_play.last['text'] == 'START'
    assert not view._original_playing
    assert view._original_frame_idx == 1
    assert pending in view.cancelled

    view._toggle_original_playback()
    assert view.btn_play.last['text'] == 'PAUSE'
    advance_to_end(view)
    assert view._original_frame_idx == view._original_total_frames - 1
    assert not view._original_playing
    assert view._original_finished
    assert view._original_after_id is None
    assert view.btn_play.last['text'] == 'RESTART'

    view._toggle_original_playback()
    assert view._original_playing
    assert view.btn_play.last['text'] == 'PAUSE'
    assert view._original_frame_idx == 1  # first frame was rendered, then loop advanced
    advance_to_end(view)
    assert view.btn_play.last['text'] == 'RESTART'
    view._close_original_media()


def test_seeking_back_from_end_resets_start_and_slider_end_means_restart(tmp_path):
    view = DualView()
    view.video_path = make_video(tmp_path / 'seek.avi')
    view.show_source_home_view()

    view._seek_original_from_slider(view._original_total_frames - 1)
    assert view.btn_play.last['text'] == 'RESTART'
    view._step_original_frame(-1)
    assert view.btn_play.last['text'] == 'START'
    assert not view._original_finished
    view._step_original_frame(1)
    assert view.btn_play.last['text'] == 'RESTART'
    view._seek_original_from_slider(0)
    assert view.btn_play.last['text'] == 'START'
    view._close_original_media()


def test_importing_another_media_resets_finished_state_without_touching_analysis(tmp_path):
    first = make_video(tmp_path / 'first.avi')
    second = make_video(tmp_path / 'second.avi')
    view = DualView()
    view.video_path = first
    view.show_source_home_view()
    view._seek_original_frame(view._original_total_frames - 1)
    assert view.btn_play.last['text'] == 'RESTART'

    latest = np.full((16, 24, 3), 123, np.uint8)
    view._analysis_latest_frame = latest.copy()
    view.current_frame_idx = 3
    view._remember_original_media(second)
    view.video_path = second
    view.show_source_home_view()
    assert view.btn_play.last['text'] == 'START'
    assert view._original_frame_idx == 0
    assert not view._original_finished
    assert view._original_path == second
    assert view.current_frame_idx == 3
    view._close_original_media()


def test_home_and_analysis_keep_independent_playback_labels(tmp_path):
    view = DualView()
    path = make_video(tmp_path / 'home.avi')
    view.video_path = path
    view.show_source_home_view()
    view._seek_original_frame(view._original_total_frames - 1)
    assert view.btn_play.last['text'] == 'RESTART'

    # Analysis Home does not take over the original video's completion state.
    view.video_playing = False
    view.show_analysis_home_view()
    assert view.btn_play.last['text'] == 'START'
    view.video_playing = True
    view.show_source_home_view()
    assert view.btn_play.last['text'] == 'RESTART'
    assert view.video_playing is True
    assert view._original_frame_idx == view._original_total_frames - 1
    view.show_analysis_home_view()
    assert view.btn_play.last['text'] == 'PAUSE'
    view._close_original_media()


def test_single_frame_image_never_becomes_restart(tmp_path):
    image_path = str(tmp_path / 'still.png')
    assert cv2.imwrite(image_path, np.zeros((20, 30, 3), np.uint8))
    view = DualView()
    view.video_path = image_path
    view.show_source_home_view()
    view._toggle_original_playback()
    assert view.btn_play.last['text'] == 'START'
    assert not view._original_playing
    assert not view._original_finished
    view._close_original_media()
