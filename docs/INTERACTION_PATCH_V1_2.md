# Dropen3 interaction update — patch v1.2

## Scope

This patch targets the previously delivered **Dropen3 refactored v1.1**. It is a presentation and interaction update, not a new scientific implementation or a production release. `legacy/Dropen3_new.py`, `docs/migration_map.json`, standalone scientific helpers, existing numerical processing loops, table/measurement schemas and physical formulas have not been rewritten. Scientific coordinates still refer to original image pixels; verify selection behavior against the reference on approved media before scientific use.

### Changes

- Fixed-size preview area: tall and high-resolution images/frames are fitted to the available widget without growing the window or hiding controls; resizing triggers a coalesced redraw. Display-only scaling does not replace the source image used by the scientific workflows.
- Viewer zoom from Fit (1x relative to fitted image) to 32x; reciprocal 1.2x steps; cursor-anchored wheel zoom where possible, bounded pan, source-coordinate visual crop and Fit reset. Zoom and crop survive preview frame navigation. The visible image export continues to use a source-resolution crop, not screen-resampled pixels.
- Pixel-preserving nearest-neighbor magnification, with matching pixel-center mapping even at fractional display scales. Fit/downsampling may use area interpolation. Hover magnifier samples the stored original-resolution frame and reports `(x, y)` and RGB; analysis overlays present in that stored frame are not removed.
- Main viewer: A/Left and D/Right step exactly one frame; pause playback; synchronize slider and zero-based frame counter; never go beyond frame limits; ignore editable input focus and avoid changing the preview index during active analysis. Preview playback retains its legacy 30 ms scheduling interval (not acquisition FPS).
- Bounded, zoomable HighGUI frame and point-selection previews for WLS (both modes), impact (envelope, interfacial baseline, spray), manual inclined-line selection and static baseline/three-point selection. A/D or arrow keys work in frame selectors, scroll wheel magnifies, F resets the view. Full key codes are handled without the legacy 8-bit mask. Mapped click coordinates refer to the source/ROI pixels. Changing frame clears pending baseline points; the three impact baseline loops now reuse the selected frame until the index changes rather than repeatedly reopening the same frame. The legacy manual inclined-line selector still retains an already-defined line when navigating; pending clicks are reset.
- Native OpenCV rectangle ROI selectors, binary/debug windows, scientific processing, and full English-language conversion are outside this patch. Frame decoding remains synchronous; performance on particular codecs or multi-gigabyte files has not been benchmarked.

### Traceability

- The 79 original app methods still resolve with their original signatures. Of these, 50 methods retain exact source and AST; 29 have intentionally changed interaction bodies recorded in `docs/interaction_changes.json` with immutable-original and updated-source fingerprints. All 11 original standalone helper functions and the original Tooltip class retain their ASTs. `docs/migration_map.json` continues to identify the frozen v1.1 extraction baseline. The updated structural test verifies original source hashes and requires the explicit change list and updated fingerprints, while still requiring exact original source and AST for untouched methods. The interaction manifest is not scientific approval or proof of numerical equivalence.
- Original SHA-256: `17cff646fb974270956df56a3588655c26e029eb9b17fe54716652dc4acf7659`.

### Installation and checks (Windows, PowerShell)

Extract the patch ZIP **at the project root** (the folder containing `dropen3/`, `tests/`, `docs/`). Review any local changes before overwriting the included files. No dependency installation or source replacement under `legacy/` is required.

```powershell
py -3.12 -m pytest -q
py -3.12 scripts/smoke_preview.py --highgui
py -3.12 -m dropen3
```

Manual check on native Windows: import a portrait video (e.g. 2160x3840), maximize/resize, Fit, scroll in/out, hit the maximum and step out, drag a zoom selection, compare Hover pixel colors, step with A/D and Left/Right in both main and frame setup windows, verify frame counter/slider, confirm clicked baseline points on the same frame at different zooms. Exercise static, WLS, and impact workflows on approved datasets. Rebuild the Windows executable from the updated source only after native checks pass.

### Executed evidence

- Python 3.13.5 / Linux: `python -m compileall -q dropen3` — PASS.
- Python 3.13.5 / Linux: `python -m pytest -q` — 45 passed. Includes original synthetic differential tests, source integrity, geometry, pixel-color preservation, fractional-scale mapping, key codes, frame stepping, clamping, mock picker interaction and focus protection.
- `xvfb-run -a -s '-screen 0 1280x1024x24' python scripts/smoke_preview.py --highgui` — passed actual isolated Tk rendering and OpenCV QT5 window creation, 2160x3840 frame, resize, Fit, 32x zoom/zoom-out, original frame equality. The OpenCV Qt backend emitted missing bundled font-directory warnings; the checks passed. CustomTkinter was missing and was stubbed for import only in the isolated Tk check; no full app instance or real physical key/mouse event was tested.
- Full application startup, native Windows/Linux interaction, video import and experimental/scientific workflow equivalence, executable packaging, and manuscript validation — NOT VERIFIED in this environment.
