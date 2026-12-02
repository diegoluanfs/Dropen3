# Dropen3 v1.3 — Stage Navigation, Pan and Binary Toolbar

## Scope

This incremental patch restores a consistent toolbar to selection windows and
binary diagnostics. It changes presentation, selection-stage orchestration and
image export; it does **not** intentionally change scientific formulas.

## Controls

| Control | Multi-stage setup (WLS / impact) | Binary diagnostic |
| --- | --- | --- |
| Previous / Next | Previous/next **selection stage** | Previous/next **retained diagnostic frame** |
| A / D, Left / Right | Previous/next **video frame** during frame selection | Previous/next retained frame |
| Frame slider | Seek the selected video frame | Scrub through retained frames |
| Zoom + / Zoom - | Magnify the selection image | Magnify binary image |
| Mouse wheel | Magnify the image | Magnify binary image |
| Left drag while zoomed | Pan the image without selecting measurement points | Pan the image |
| Stationary left click | Select a measurement point when applicable | No measurement action |
| Shift + left drag while zoomed | Draw a ROI rather than pan in ROI selection | No measurement action |
| Fit / F | Return to full-frame view | Return to full-frame view |
| Save Frame | Export current full-resolution frame, including any measurement annotations | Export selected diagnostic mask |
| Copy Frame / Ctrl+C | Copy current full-resolution frame as an image | Copy selected diagnostic mask as an image |

Images exported by Save/Copy **exclude** instruction banners, toolbars and
sliders. The original source image and measurements are not modified by
preview, zoom, pan, saving or clipboard operations.

The binary viewer retains a bounded recent-frame history up to **64 MiB per
viewer**. Following the newest frame resumes when the last retained frame is
selected. Diagnostics are not forced to stay on top of the main application.

## Stage protocol

- Hysteresis WLS: frame selection → baseline selection → analysis.
- Hysteresis WLS (Pre-deposited Drop): frame selection → baseline → ROI → analysis.
- All three impact workflows: background frame → baseline → analysis.
- Previous from baseline returns to the selected reference frame.
- Previous from ROI returns to baseline for re-selection.
- Next from baseline is enabled after **two source-resolution points**.
- Frame navigation through A/D, arrow keys and slider remains independent.

The legacy single-step manual baseline picker keeps its existing frame controls.

## Validation and limitations

- Automated tests include stage transitions, panning, shift-drag ROI, slider,
  native-resolution frame saving, pixel-preserving exports and binary history.
- OpenCV HighGUI + tkinter smoke exercised under an off-screen Linux display.
- The Windows image clipboard uses the Win32 CF_DIB API and requires native
  Windows testing. The build must be regenerated to include this patch.
- A dependency conflict unrelated to Dropen3 was reported by the local Linux
  `pip check` (moviepy / pillow); it does not demonstrate Windows build health.

## Windows instructions

```powershell
cd C:\Users\diego\Desktop\projetos\dropen3
Expand-Archive -Path "$env:USERPROFILE\Downloads\Dropen3_stage_pan_binary_toolbar_patch_v1_3.zip" -DestinationPath . -Force
py -3.12 -m pytest -q
py -m dropen3
```

The original monolithic reference under `legacy/` remains unmodified.
