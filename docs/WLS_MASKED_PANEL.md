# Hysteresis — Generate Masked Frames Panel

One non-modal export dialog is shared by `WCA_WLS_DINAMICO` and `WCA_WLS_PRIMEIRO_FRAME`.
The traditional background subtraction and the pre-deposited direct/Otsu segmentation remain untouched. Capture takes place after the existing measurement and drawing operations. For pre-deposited droplets, contour and contact coordinates have already been translated back to the original frame; the diameter endpoints retain their original ROI-local coordinates because `calcular_diametro` draws inside that ROI. No angle is fitted again.

- The Data Table uses one-based frame numbers and `frame / fps` time. Reference frame 0 preserves that convention; a reference of 1 makes the first video frame time zero. Time selection rounds to the nearest frame using the FPS actually used during measurement, not a guessed recording rate.
- Only frames with measured contours are exported. Background-only / missing detections are rejected explicitly; invalid individual angles appear as N/A when enabled.
- Raw and annotated images are stored as lossless temporary PNGs, plus the already measured geometry. All native overlays enabled gives the original annotated image; selective overlays are drawn from the saved geometry on the raw image. Angle values and timestamps are optional separate caption bands.
- The default crop is the full frame, and cropping occurs after overlays. PNG, TIFF, JPEG and PDF are supported. PNG/TIFF recommended for lossless export; PDF is raster, JPEG lossy. Native crop pixels retained; output metadata 300 DPI. Max 60 frames and 100 million output pixels.
- Home navigation does not invalidate the dialog. Reset/import/restart/method changes invalidate the cache. Restart WLS after installing to populate it. No `grab_set`, `wait_window`, or topmost setting in the form. Native save dialog is temporarily modal; export itself is synchronous.
- Temporary storage and encoding add CPU and disk overhead (two PNGs per measured frame); assess on long experimental videos. Cache failures warn and disable export, not scientific processing.
- Installer checks source fingerprints before editing the two WLS loops, keeps a backup under `.git`, and modifies only explicit anchors. It does not update or replace existing Drop Impact / Spray exports.

Run `py -3.12 -m pytest tests/test_wls_masked_panel.py tests/test_analyze_dropdown_ui.py tests/test_structural_integrity.py -v`, then the full suite. Validate both WLS methods with actual recordings, including non-zero ROI offsets, restart, Home navigation, and missing frames.
