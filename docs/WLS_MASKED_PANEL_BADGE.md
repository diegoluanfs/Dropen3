# Hysteresis masked panel — in-image information block

Requires the automatic WLS frame grid patch. Applies to both WLS Hysteresis methods only.

- Each cropped frame contains a rounded dark-gray information block at its top-left corner, with a dark border and white bold text: `Target: ... s` and `Frame: ...` on separate lines. Optional left/right angle values are included inside the same block.
- Target time follows the existing Data Table convention (frame / recorded analysis FPS, reference 0 in the UI). Seconds remain the unit used by Hysteresis; the illustrative millisecond reference image does not change the time convention.
- The block is fitted using measured glyph bounds; exceptionally small crops are rejected with a clear message instead of clipping labels or changing the image scale. A block may cover a small portion of the image near the top-left corner; use a wider crop if necessary.
- Native tile dimensions are unchanged, no external caption strip is reserved, and the existing 8-pixel grid gap remains. The original cached frame and all scientific overlays outside the block are unchanged. The information block is applied to an export-only copy, after cropping.
- Automatic frame sequence, exact grid dimensions, modeless form, selectable scientific overlays, 300 DPI export and PNG/TIFF/JPEG/PDF formats are preserved. No changes to the WLS algorithms or other methods.
- Run `py -3.12 -m pytest tests/test_wls_panel_badge.py tests/test_wls_panel_grid.py tests/test_wls_masked_panel.py -v`, then the full suite.
