# Dropen3 v1.3 — Guided selection and Windows branding

Apply to the v1.3 project after the interaction, bootstrapper, and logo build fixes. Only changed/new files are included. The original reference and official PNG are unchanged.

## Interaction changes

- All eight active menu methods (three static, two hysteresis, three impact/spray) have brief green English guidance in their interactive setup windows. The auxiliary circular-fit ROI and manual baseline picker also have guidance. The static review windows and impact parameter dialog have instructions.
- A fixed dark guidance band is above preview pixels; its height is accounted for in mouse coordinate mapping and zoom anchoring. Instructions do not modify acquired image data. Existing baseline/point overlays remain. Video frame controls remain A/D and Left/Right; scrolling zooms and F restores fit.
- The guided ROI replaces the OpenCV built-in selector: click and drag, Enter/Space to confirm, R to clear, Esc to cancel. Source-coordinate bounding rectangle uses endpoint differences, with a zero rectangle for cancellation. In pre-deposited WLS, cancelling ROI now exits setup before analysis, rather than passing None to the original code's tuple unpacking. In tangent ROI confirmation, use Y/Enter to accept or R to reselect; Esc cancels. Verify the exact same pixel selections and resulting data in both versions on approved research media.
- Visible Portuguese text found in affected windows, chart labels, status messages, and export file-type dialogs was translated. Legacy source, internal identifiers, scientific data/column keys, and existing output formats remain unchanged. This is not a complete English-source audit.
- The new multi-resolution transparent ICO is derived from the existing official PNG; PyInstaller and the independent C# launcher both receive the icon, and Tk uses the branded window icon. The frozen build probe and release manifest require the assets. Native Windows build and icon display remain unverified.

## Evidence

- Python 3.13/Linux: `python -m pytest -q`: 72 passed. Tests include existing structural and representative scientific differential checks, guidance rendering, selection coordinate mapping, ROI cancellation, icon resolutions and packaging contracts.
- Linux/Xvfb: native Tk window icon and HighGUI guided 2160 x 3840 preview opened; fit and 32x crop checked. Full native CustomTkinter application, native Windows/C# build, experimental workflows, and scientific equivalence for entire workflows are not verified.
- Legacy SHA-256: `17cff646fb974270956df56a3588655c26e029eb9b17fe54716652dc4acf7659`. Existing scientific calculation bodies were not intentionally changed; `interaction_changes.json` records scoped method edits and previous source digests. No repository operation performed.

## Build and check

From the project root in Windows PowerShell:

```powershell
py -3.12 -m pytest -q
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\windows\build_windows.ps1 -IncludeRepairArchive
```

Move any previous `dist/Dropen3-v1.3*` outputs to a safe backup location before building (the script refuses overwrites). Launch `dist/Dropen3-v1.3/Dropen3.exe`, open `--diagnose`, check icons and use real research media to check each guided method. Windows Explorer may cache icons from older builds. The original experimental inputs and the previous release must be preserved.
