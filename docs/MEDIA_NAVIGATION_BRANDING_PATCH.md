# Dropen3 v1.3 — Media selection, frame navigation and branding

## Scope

- Static Angle (WCA) accepts image files; Hysteresis (HIS), Drop Impact (DROP), and Spray Impact (SPRAY_IMPACT) accept video files. The toolbar Import and method-specific file chooser use the same mode-specific extension filters and validate decoded media. Prior media remains unchanged when the new file is rejected or selection is cancelled. Before a mode is chosen, the toolbar supports both types. Existing selection of the mode persists on return to the main menu.
- Existing video selector windows with A/D and Left/Right navigation now provide a mouse-operated frame slider and numeric frame position. This covers both hysteresis reference selectors, the three impact background selectors, their three baseline selectors, and the manual baseline frame selector (nine selectors total). Static image selectors and single-frame point/ROI selections do not expose video navigation. Slider marks and guidance live outside measurement pixels; zoom remains unchanged when seeking, and the existing impact baseline reset on frame changes also applies to slider movement.
- The official logo is included in the headings and title-bar icons of application-owned Tk/CustomTkinter dialogs, frame/point/ROI previews and binary diagnostics. Figure windows use the window-manager icon, not a watermark. Windows HighGUI title-bar icons are best effort; the preview itself includes the logo when screen space allows. The C# setup window uses its existing embedded icon in its heading. Native operating-system file pickers and message boxes, and transient titleless tooltips, remain under their existing toolkit styling.
- Application-controlled new guidance and validation messages are in English. A full language audit of the previously inherited application is outside this patch.
- The original scientific reference and numerical helper modules are unmodified. Interaction changes are explicitly fingerprinted in `interaction_changes.json`; scientific processing loops have display-only changes for branded binary views. No independent scientific equivalence claim is made.

## Verification performed

- `python -m pytest -q`: 114 passed in the reconstructed Linux/Python 3.13 environment (including tests of media decoding, type restrictions, slider mapping, source integrity and representative scientific functions).
- A native Tk popup icon/logo and OpenCV Qt HighGUI portrait preview (3840 x 2160 source array) with an injected slider seek were exercised under Xvfb. The original frame remained unchanged. This is not a full manual interaction test.
- Reference SHA-256: `17cff646fb974270956df56a3588655c26e029eb9b17fe54716652dc4acf7659` (same as the supplied monolith).
- CustomTkinter was unavailable in the test environment; import-only stubs were used where required. One test-fixture adjustment reuses the same stub class to avoid inconsistent MRO checks when the media tests run before the scientific tests. Windows GUI, Win32 HighGUI icon behavior, C# compilation and native EXE build remain unverified. Tests may skip platform-specific checks on Windows.

## Apply and build

Extract the incremental ZIP at the project root after backing up any local edits. It expects the previously distributed v1.3 Guidance & Icon Patch and UTF-8 Fix. Run `py -3.12 -m pytest -q` and `py -m dropen3`. Validate a still image in Static Angle and a video in each video mode; also check all selector sliders, keyboard controls, baseline/ROI coordinates, diagnostic windows, and logos. Then back up the previous distribution and run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\windows\build_windows.ps1 -IncludeRepairArchive`.
