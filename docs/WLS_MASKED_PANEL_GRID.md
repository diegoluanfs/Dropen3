# Hysteresis masked panel — automatic frame grid

Applies only to both WLS Hysteresis methods. Requires the existing Hysteresis masked panel patch. The measurement pipeline and frame cache are unchanged.

- Initial frame: one-based Data Table frame ID.
- Frame interval: positive integer distance in frames (10 means 26, 36, 46, ...).
- Rows and columns: exact panel dimensions. The number of images is rows × columns, populated left to right, then top to bottom. For 26, 3 rows, 1 column and interval 10, export 26, 36, 46. Two rows and one column export only 26 and 36.
- Live selection summary reports the count, last frame, selected IDs and IDs not currently measured. No measured frame is silently replaced with a neighboring frame. Revalidation occurs at export.
- Frame number and time in seconds are always printed; time is frame / analysis FPS, matching the WLS Data Table convention in the preceding patch. No new recording FPS or reference frame input. Angle labels remain optional.
- Full-frame crop default, individual overlays, native pixels, 300 DPI metadata and PNG/TIFF/JPEG/PDF export remain available. Limits: six columns, 60 images and 100 million panel pixels.
- The modeless window still permits Home navigation. Session validity is checked before rendering and again after the native save dialog.
- Export generation is synchronous; no change to the measurement algorithms, session cache, Drop Impact or Spray exports.
