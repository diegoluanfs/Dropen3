# Dropen3 v1.3 — Inline WLS diagnostic parameter header

## Scope

Presentation-only adjustment to `make_wls_figure` in
`dropen3/ui/wls_diagnostics.py`.

- Keep the main `Full WLS Diagnostic` title in bold on the left.
- Render the recorded `Tangent Points requested` and `Points used` as a muted,
  right-aligned annotation **on the same horizontal header row**, not beneath
  the title.
- Reserve a small margin between that row and the three top chart titles.
- Preserve all six plots, their geometry, scientific curves, legends, masks,
  data arrays and contact overlays.

The layout uses these configurable values in
`dropen3/assets/appearance.json`: `charts.diagnostic_header_y`,
`charts.diagnostic_content_top` and `charts.diagnostic_metadata_color`.

## Validation

`python -m pytest -q` checks the previous scientific and UI regression
suite plus the header's rendered bounding boxes, alignment and content.
Native Windows rendering still requires visual verification.
