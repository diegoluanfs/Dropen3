# Generate Frames from Video — shared panel layout

Reuses `panel_frame_selection`, `panel_defaults`, and the masked-panel badge and saver. The original menu callback remains in `SegmentationMixin`, delegating to the new export-only module. No scientific analysis or masked export changes.

- Automatic six-frame suggestion (fewer when needed), manual interval or target times, one Reset defaults button preserving the active selection mode, collapsed Advanced settings, live validation, full-frame default crop.
- Hysteresis labels use one-based WLS Data Table numbering; OpenCV seeks to label minus one. Impact keeps zero-based numbering. Hysteresis defaults to seconds and impact to milliseconds. Raw video can export frames outside the measurement cache. WLS acquisition timing is suggested from the matching cache when available. Otherwise file FPS is a suggestion that must be confirmed. Calibration changes are local to export.
- Identical in-image Target/Actual/Frame badges, native pixel size, 8 px gutters and PNG/TIFF/JPEG/PDF outputs. The panel no longer uses a separate Matplotlib preview: the modeless settings remain open after saving, matching the masked panel behavior. Explicit rows and columns are respected; the legacy zero-column auto mode is replaced by valid automatic defaults and shared Fit rows control.
- All requested frames must decode successfully; no partial image is saved. No segmentation or analysis overlays; ROI and informational badges are the only modifications to the decoded source pixels.

Run from repository root after installing the previous masked-panel patches:

```sh
python /path/to/apply_patch.py --check
python /path/to/apply_patch.py
python -m pytest tests/test_video_frames_panel.py tests/test_analyze_modeless.py tests/test_structural_integrity.py -q -rs
python -m pytest -q -rs
```
