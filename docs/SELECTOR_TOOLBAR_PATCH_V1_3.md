# Selection-window toolbar restoration (v1.3)

## Purpose

Restore visible, backend-independent controls to the OpenCV selection dialogs. The toolbar is placed **below the step-specific green instruction text and above the scientific image/video preview**, never on the original measurement pixels. This is distinct from the main application toolbar, which remains on the main window.

## Controls

- **Previous / Next:** available only for multi-frame video selection, generating the existing `A` / `D` navigation actions. The video workflow remains responsible for decoding and updating the frame. The endpoints are disabled.
- **Zoom + / Zoom -:** adjust the display zoom without modifying measurement data or source pixels.
- **Fit:** restore the complete frame and centered pan, equivalent to `F`.
- **Reset:** available for manual frame/base or ROI reset workflows, equivalent to `R`.
- **Confirm / Accept:** invoke the workflow's existing Enter or `Y` confirmation; automatic point-selection stages continue after the required clicks rather than allowing premature confirmation.
- **Cancel:** invoke Escape, retaining cancellation and resource-cleanup behavior in the calling workflow.
- The original **frame slider**, A/D, arrow keys and mouse-wheel zoom remain available.

## Safety and compatibility

- The content region begins at `FramePicker.header`, now the **sum** of `guidance_height` and `toolbar_height`. Hit testing excludes both bands and the frame slider from scientific click callbacks.
- ROI drag release across the toolbar still clips to image bounds, so a drag is not left unfinished.
- The native HighGUI window remains `cv2.WINDOW_NORMAL` and manually resizable. The new toolbar is visible even on backends without a native OpenCV menu bar.
- Window icons are retained; no duplicate logo or product-name banner is added inside child-window content.
- This patch does **not** modify algorithms, numeric processing, fitting thresholds, video decoding or plotting logic.

## Windows validation

```powershell
py -3.12 -m pytest -q
py -m dropen3
```

Validate WLS (Pre-deposited Drop), both frame-selection dialogs in Drop Impact, baseline and ROI selection, slider navigation, keyboard controls and toolbar mouse actions. The automated suite is not a substitute for validating native HighGUI resizing and pixel selection on the target Windows machine.
