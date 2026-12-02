# Dropen3 v1.3 — Live binary preview controls visibility

## Observation

After extensive moving and resizing of the live binary diagnostic window on Windows, a toolbar resembling the older HighGUI binary viewer could appear. The previous Tk binary preview intentionally kept its own `ttk` control toolbar packed at all times, so a Tk redraw could make it conspicuous even though no HighGUI instance was invoked.

The legacy `BinaryViewer`/`FramePicker` class remains in the code for compatibility, but production Drop Impact/Hysteresis calls use `TkBinaryViewer`. The exact appearance of the user's unexpected menu has not been independently verified by screenshot.

## Change

* The `TkBinaryViewer` secondary toolbar starts **collapsed** and does not use `pack` until explicitly expanded.
* A small `Controls` button in the existing footer expands/collapses the optional toolbar; `F2` does the same.
* When expanded, the controls are arranged in three rows of three to fit the minimum-size window without clipping.
* The image canvas's `<Configure>` handler only schedules the image redraw; it never expands the toolbar.
* `Previous`, `Next`, `Live`, `Zoom`, `Fit`, `Save Frame`, and `Copy Frame` remain available on demand. Wheel zoom, pan, keyboard shortcuts, slider and live history are preserved.
* No OpenCV native GUI or GIL-sensitive event pump is reintroduced. There are no changes to binarization, WLS, contact angles or data collection.

## Limitations

The specific on-screen menu reported in Windows has not been provided as a screenshot. This patch removes unintended appearance of the *Tk optional controls* after redrawing; it does not claim to diagnose unrelated Windows native menus or OpenCV selection windows.

## Verification

`xvfb-run -a python -m pytest -q` — 231 passed.

The Tk regression creates the live preview, moves/resizes it repeatedly while feeding binary frames, ensures the toolbar stays hidden, explicitly expands it, resizes again, collapses it, and verifies frame history and unchanged binary pixels.

Manual Windows: start a live Hysteresis/Drop Impact WLS binary preview; move/resize both windows repeatedly; verify the optional controls do not pop up; click Controls and F2 to toggle; confirm zoom/history/export; reset and restart.
