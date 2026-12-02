# Dropen3 v1.3 — unified chart layout and top-bar branding

## Scope

Presentation-only update to the modular Dropen3 project following the collaborator's WLS Full Diagnostic Panel integration. No scientific estimators, thresholds, measurement rows, fitting calculations, binary viewer images, or original/analysis video separation are changed.

## Chart visual contract

- A common set of chart appearance tokens is loaded from `dropen3/assets/appearance.json` for ordinary plots and the WLS diagnostic.
- Chart titles are **bold**; axis X and Y labels are **bold** with configured size, family and spacing. Legends, tick labels, annotations and axis spines use consistent styling.
- Hysteresis multiple-plots use aligned subplot labels and layout, preserving their existing data scales, curves and measurements.
- The WLS 2 × 3 dashboard has six axes boxes with equal width and height, independent of whether an axis has a color bar. Color bars live in their own axes beside the related panel.
- Image panels retain undistorted pixel proportions by expanding the displayed bounds when necessary; original binary image pixel data is never changed.
- Styling configuration can later be exposed by a Preferences UI; values are currently read at application start. For instance, modify `charts.panel_box_aspect`, `charts.panel_column_spacing`, or `charts.axis_label`.

## Branding

- The official app icon continues in the Windows title bar.
- A compact, proportionally scaled official logo is included at the left of the main top toolbar (before Home); the existing larger sidebar logo is preserved.
- No logo is inserted into binary video frames, measured images, figures or exported plots.

## Audit and testing

- `docs/interaction_changes.json`: update the fingerprint **only** for `LayoutMixin.setup_ui` to match the new top-bar logo. The immutable original monolith and scientific source fingerprints remain unchanged.
- Regression tests cover equal WLS axes boxes after rendering, bold labels, unmodified binary data, and title-bar/top-toolbar branding.
- Not yet verified on Windows: native window-icon appearance, compact toolbar fit at non-default display scaling and UI interaction with the graphical backend.
