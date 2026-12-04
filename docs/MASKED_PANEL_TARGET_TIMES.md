# Masked Frames Panel — Target Times

Applies to Weighted Least Squares, WLS (Pre-deposited Drop), Envelope-Diameter Method, Interfacial Baseline Method and Spray & Secondary Droplets. Requires the previous WLS badge and impact overlay updates.

## Usage

- **By Frame Interval** retains initial frame, frame interval and exact rows × columns selection.
- **By Target Times** selects frames using comma-separated signed decimal times (decimal point). Set **Reference frame (t = 0)** to the initial frame of interest, **Recording FPS** to the actual acquisition rate, and choose seconds or milliseconds. Use **Fit rows to target times** or set the grid manually. Excess grid cells remain blank; insufficient capacity is rejected. Switching time unit interprets the entered values in the newly selected unit; it does not convert the text automatically.
- WLS frame numbers are one-based, with reference 0 permitted as the virtual Data Table origin. Impact frame numbers are zero-based. WLS defaults to seconds and analysis FPS; impact defaults to milliseconds and derives FPS from the analysis time step (`params['dt']`) where available. File FPS is detected separately and is informational only. Export calibration does not recalculate scientific results.
- The target frame is `reference + round(target_seconds * recording_fps)`. Nearest-frame rounding uses exact rational arithmetic with ties to even, matching Python's legacy `round` convention. Negative times before the reference are permitted when the selected frame exists. Input order is preserved. Duplicate frame IDs require confirmation. The badge always shows Target and Frame; it adds Actual only when the requested time differs from the acquired frame time.
- Unavailable measured WLS/spray frames are rejected. Frames outside the known video range are rejected. No partial export is saved. Limit: 6 columns, 60 cells, 100 million canvas pixels. All existing overlays, crop, native resolution, and PNG/TIFF/JPEG/PDF exports remain available.

## Validation

Run `py -3.12 -m pytest tests/test_panel_frame_selection.py -v` and `py -3.12 -X faulthandler -m pytest -q -rs`. The shared selector and the two existing panel composers are the only runtime modules changed. No scientific processing methods or integrity manifests are changed. Previous source hashes are checked before replacement, with backups under `.git/dropen3-patches`.
