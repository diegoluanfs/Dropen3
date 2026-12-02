# Dropen3 v1.3 — live binary preview GIL stability

## Defect

On Python 3.12 / Windows, dragging or resizing application or HighGUI windows during Drop Impact WLS could terminate the **entire process** with `PyEval_RestoreThread` while `cv2.waitKeyEx()` was running in a Tk `after(...)` callback.

This is a *fatal native runtime abort*, not a catchable Python exception.

## Change

The continuously updated binary diagnostic preview now uses a separate Tk `Toplevel` and a `Canvas` image, without calling OpenCV `namedWindow`, `imshow`, `waitKey`, `waitKeyEx`, `pollKey`, or `destroyWindow` in the streaming workflows.

* The live preview is updated by scheduled Tk callbacks (coalesced to approximately 60 Hz).
* Navigation: Previous / Next / Live, slider, A/D or left/right arrows.
* Zoom: wheel and Zoom +/-; panning: left drag when zoomed; Fit: button or F.
* Save Frame, Copy Frame, and Ctrl+C continue exporting the original binary pixels, without preview decoration.
* History uses a bounded memory budget (up to 64 MiB for binary frames).
* Close and reset paths dispose of preview windows and release image references.
* The official Dropen3 window icon remains in the child title bar, not in the mask.
* The underlying masks, contour fitting, angle calculations, video decoding, and result storage are unchanged.

## Deliberate boundary

Interactive **setup/ROI/base-point selectors** continue using `FramePicker`/OpenCV HighGUI, because they capture scientific input. Those dialogs are not part of the continuous Drop Impact/Hysteresis preview and are **not** migrated by this patch. A future separate migration may be considered if a related crash is observed while selecting points.

The original `BinaryViewer` class is retained for API/test compatibility, but all production `show_binary_preview` calls now create `TkBinaryViewer` instead.

## Validation

Run `py -3.12 -m pytest -q` and `py -3.12 -X faulthandler -m dropen3` on Windows. The automated suite includes an actual Tk window resize/move and 30+ sequential video frames under Xvfb on Linux. It cannot guarantee identical Win32 native behavior; real Windows runtime verification is still required.

Manual regression: open a Drop Impact WLS video, enable binary preview, start analysis, drag/resize the binary child and main app for multiple seconds, pause/resume, browse history, save/copy a frame, reset, repeat in Hysteresis WLS.
