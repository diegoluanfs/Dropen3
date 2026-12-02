# Dropen3 v1.3 — Binary menu chronology and child window placement

## Evidence available

The public GitHub commit history was not accessible from the execution environment.
The sequence below was inspected by comparing **local archived incremental patch
sources**, not by asserting specific remote Git commit SHAs:

1. **Most recent (collapsible Tk controls):** `tk_binary_viewer.py`, from
   `Dropen3_binary_controls_collapsed_by_default_v1_3.zip`. An optional `ttk`
   toolbar starts hidden and appears only via **Controls** / **F2**. The main
   footer had a standard Tk/ttk light appearance.
2. **Previous (always-visible Tk controls):** `tk_binary_viewer.py`, from
   `Dropen3_fix_GIL_window_move_resize_tk_binary_preview_v1_3.zip`. The same
   `ttk` commands were always visible above the image, arranged in rows.
3. **Earlier (dark HighGUI toolbar):** `binary_viewer.py` / `FramePicker` /
   `selection_toolbar.py`, from `Dropen3_stage_pan_binary_toolbar_patch_v1_3.zip`.
   A dark, compact button strip was painted in reserved pixels. However, the
   continual `waitKeyEx` pump caused a fatal CPython GIL error under Windows
   when the application window was moved or resized.

## Applied visual decision

Restore a compact **dark** presentation consistent with the earlier toolbar,
using only Tk widgets. The optional commands remain collapsed until clicked,
so the live mask stays visually clean. The default footer contains status,
Controls, a frame slider, and a frame counter. **F2** expands the dark menu.
The menu and logo are never rendered into the binary mask or exported frame.

## Placement contract

* Tk / CTk dialogs and WLS selection dialogs initially open centered over
  the current main window and are clamped to screen bounds.
* Interactive HighGUI setup / ROI / baseline selection windows are also
  initially centered over the main app, without changing image transforms.
* Matplotlib figure-manager windows are positioned relative to the main app
  **only when first opened**. Moving an already-open chart stays respected.
* The continuously updated binary preview deliberately opens **smaller**
  (about 62% of parent dimensions, capped at 780 × 560 logical pixels) and
  offset right and down (up to +180/+120 logical pixels). Screen-bound clamping
  avoids off-screen placement.
* Native operating-system file dialogs and tiny hover tooltips remain managed
  by their respective platform/toolkit; their positioning is not overridden.

These are strictly visual changes. No scientific measurements, source frames,
contour data, angle-fitting routines, WLS diagnostics, frame navigation, or
live OpenCV HighGUI event-loop behavior have been modified.

## Validation and limitations

Automated tests include geometry calculations, on-screen clamping, Tk window
placement, binary window resize/move, dark menu visibility, preservation of
hidden controls, and non-jumping plot windows. Native behavior must still be
checked on Windows 10/11 with display scaling and any secondary monitors.
