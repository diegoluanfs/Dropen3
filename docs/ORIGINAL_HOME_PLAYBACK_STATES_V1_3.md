# Original Home playback controls (Dropen3 v1.3)

## Behavior

The **Start/Pause** button in the original-media **Home** viewer now supports:

- **START**: source video is ready or manually paused; click to play/resume.
- **PAUSE**: source video is currently playing; click to pause at the current frame.
- **RESTART**: source video has reached the last decoded frame; click to seek to frame 0 and replay.

Seeking to the last video frame via the Home frame slider or Next also displays **RESTART**. Seeking to an earlier frame restores **START**. Importing **another** video restores **START** and resets the original-media timeline. A still image never enters RESTART.

The original video uses its independent `VideoCapture`, timer, position, and completed flag. Switching to Analysis Home displays the analysis-view button state; switching back to Home restores the original-view state. Neither viewer resets the other's scientific data or analysis timeline.

The separate analysis controls (*Start Analysis, Pause Analysis, Reset, Restart*) are unchanged.

## Implementation

- `dropen3/ui/media_home.py`: stores `_original_finished` and synchronizes the button according to the active viewer.
- `tests/test_original_home_playback_states.py`: state transitions, EOF, replay, seeking, new import, image behavior, and Home/Analysis Home isolation.

No scientific processing method is modified. Playback runs on the Tk mainloop, without new threads.

## Windows verification

1. Import a video, open Home, check **START**.
2. Click **START**: the label changes to **PAUSE**.
3. Click **PAUSE** mid-video: label changes to **START**. Resume and let the video end: **RESTART**.
4. Click **RESTART**: video starts from the beginning; label is **PAUSE** while playing.
5. Scrub backward, return to the end, and switch between Home and Analysis Home.
6. Import a different video and verify the label returns to **START**.

Run `py -3.12 -m pytest -q` before `py -3.12 -X faulthandler -m dropen3`.
