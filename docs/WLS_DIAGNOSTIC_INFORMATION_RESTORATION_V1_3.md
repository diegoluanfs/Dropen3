# WLS diagnostic — information visibility restoration (v1.3)

## Scope

Restores the annotations and plot-layer labels from the collaborator's full WLS
six-panel diagnostic, while retaining equal plot boxes, bold axis labels and the
application's central `dropen3/assets/appearance.json` design settings.

| Panel | Diagnostic elements retained/restored |
| --- | --- |
| 1 — Binary Zoom | Unaltered mask, green contact point and **Contact** legend |
| 2 — WLS Weight Zoom | Color-coded point weights, contact point, two legend entries and Weight w colorbar |
| 3 — Original Frame + Fits | Original video frame, WLS/OLS fitted curves, green dotted **x_contact** line, and legend with angles |
| 4 — WLS vs. OLS | **Local points**, both fit curves, dotted x_contact, legend and Weight w colorbar |
| 5 — Residuals & Weights | **Residual (size = weight)** bubbles, weighted absolute residual curve, complete legend and Weight w colorbar |
| 6 — WLS Weights & Contour | WLS exponential weights and contour Y on secondary axis, both legend entries |

Legends are drawn **inside** each panel and are tested for clipping. The sixth
legend is placed on the left at mid-height, avoiding its two diverging curves
more effectively than the earlier upper-right position. Display-only labels and
legend entries are never added to the binary video output.

### Central appearance controls

- `charts.title`, `charts.axis_label`, `charts.tick_label`, `charts.legend` — consistent type sizes.
- `charts.axis_label_weight` — bold labels.
- `charts.panel_box_aspect` — identical six plot boxes.
- `charts.diagnostic_height_scale` — dashboard vertical density (default **1.55**).
- `charts.diagnostic_legend_alpha` — legend background opacity (default **0.94**).

The figure builder uses backward-compatible defaults if the two newly added
JSON fields are absent. These settings apply to the diagnostic figure only;
other chart types and scientific data are not modified.

### Validation

`pytest` regression tests verify each legend label and diagnostic artist, both
LEFT and RIGHT, green contact lines, legend bounds, consistent axes boxes,
unchanged source arrays and unchanged WLS binary video composition.

A PNG preview may be generated separately with synthetic data. It is an
illustrative **software layout** test, not an experimental scientific result.
