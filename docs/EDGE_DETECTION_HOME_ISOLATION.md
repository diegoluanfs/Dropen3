# Edge Detection: original Home only — Dropen3 v1.3

## Behavior

- The Edge Detection toolbar button always selects **Home** and toggles a green contour overlay on the original media frame.
- This preview is computed from the independent original-media decoder at the **Home frame index**. It does not use `img_result_original` (the legacy scientific working buffer) or `_analysis_latest_frame`.
- When enabled, the overlay updates for every original frame selected by Previous/Next, slider, or Home playback. Zoom and pan still use the Home viewport.
- Clicking the button again disables the overlay and restores the raw source pixels; a newly imported source starts with Edge Detection OFF.
- **Analysis Home is never edge-annotated by this control.** Results, current analysis frame, analysis capture, timeline and measurements remain untouched.
- Edge contours are calculated using the unchanged Gaussian blur / median-based Canny / dilation / largest contour / green outline parameters, now in `dropen3/ui/source_edges.py`.
- Edge previews are display-only. No new fitted contact angles, thresholds or processing methods are introduced.

## Files

- `dropen3/workflows/segmentation.py`: the button handler now selects original Home and toggles the overlay.
- `dropen3/ui/media_home.py`: applies the overlay when showing original frames, never when showing analyzed frames.
- `dropen3/ui/source_edges.py`: isolated, side-effect-free contour renderer.
- `dropen3/ui/layout.py`: updated toolbar tooltip.
- `docs/interaction_changes.json`, `tests/test_structural_integrity.py`: auditable scientific-method change declaration.
- `tests/test_edge_detection_home_isolation.py`: regression checks for source/analysis independence and toggling.

## Windows verification

```powershell
py -3.12 -m pytest -q
py -3.12 -X faulthandler -m dropen3
```

Open a video and navigate to a frame other than frame 0. Start an analysis, click **Analysis Home**, then click **Edge Detection**. The UI should switch to **Home**, show the *original currently selected Home frame* with a green contour, and preserve the analyzed video in **Analysis Home**. Turn Edge Detection off and check the raw Home frame; turn it on again, advance the original video, and verify the contour changes on each frame.

Native Windows GUI stability and scientific-video accuracy must still be checked on the target machine; Linux headless tests do not validate the Windows application runtime.
