# Masked panel: single reset and live target text

- Removes the redundant Refresh selection information button from both export dialogs. Selection information updates automatically on edits; Generate also reads the live controls.
- Reset defaults is the only reset/refresh action. It restores suggested parameters, full ROI, default overlays and collapsed advanced settings, preserving the currently selected frame selection mode (as requested previously).
- Target times now uses an independent, wrapped text box, without a StringVar mirror. The actual text is read on Generate, even before any UI event is dispatched. The immutable selection is used for frame extraction and all Target/Actual/Frame badges. A concise terminal trace records the actual selection on export.
- Existing Fit rows and overlay actions are retained; no automatic overwriting of manual entries. The measured-frame requirement is unchanged.
- Regression covers the six manually edited values 0, 1.5, 3, 4.6, 6, 7 at 30 fps, including actual image pixels and label rendering. Tk test requires a display; Windows and native CustomTkinter integration must be checked locally.
- No scientific calculation, original-video processing or structural integrity manifest is changed.
