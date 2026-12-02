# WLS diagnostic panels: contact-relative default viewport (v1.3)

## Scope

Applies only to panels **1. Binary Zoom (No Weights)**, **2. WLS Weight Zoom**, and **3. Original Frame + Fits** within the read-only **WLS Full Diagnostic Panel** (both Hysteresis WLS workflows).

## Behavior

- The video-original panel (3) defines the common viewing region using the sampled WLS points and measured contact point.
- The same relative pixel distances from contact to all four visible borders are used to initialize panels 1 and 2.
- The binary-panel contact position is ROI-local; limits are shifted to that coordinate system without changing the zoom level.
- The default view includes the contact point, all source WLS points, and an adjustable margin. All three image panels use the same pixel scale, irrespective of ROI offsets, binary image dimensions, or differences in binary-point extents.
- Plot positions, legend contents, measured data, binary pixels, WLS and OLS coefficients, and angles remain unchanged. Users may still pan or zoom independently with the native Matplotlib toolbar after opening the window.

## Visual preferences

Set the following under `charts` in `dropen3/assets/appearance.json`:

| Key | Default | Meaning |
| --- | --- | --- |
| `diagnostic_contact_zoom_padding_ratio` | `0.15` | Fraction of the points' distance range added as margin on every side |
| `diagnostic_contact_zoom_min_padding_px` | `3.0` | Minimum image-pixel padding when the points are very close together |

Changes take effect after restarting the application.

## Testing

`tests/test_wls_contact_zoom_alignment.py` verifies left/right contact sides, binary ROI coordinate translations, preview availability/unavailability, preservation of measurements, and configurable padding. Run `py -3.12 -m pytest -q` on Windows, then open the WLS diagnostic panel for both WLS workflows with experimentally annotated videos.
