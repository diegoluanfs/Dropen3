# Dropen3 v1.3 — Analyze inline dropdown

## Scope

The Analyze action no longer opens an independent `CTkToplevel` window. It now
shows a compact `CTkFrame` positioned just below the Analyze button **inside the
existing Dropen3 window**. No scientific computations were modified.

### Interaction

- Analyze is blue while closed, red while the menu is open, and gray/disabled
  when analysis actions are unavailable (original three-phase gating).
- Click Analyze again, click outside the dropdown or press Escape to close.
- Selecting an option closes the dropdown *before* opening a graph or a WLS
  frame/side selector, avoiding window-stacking conflicts.
- The dropdown is constrained to the right and bottom edges of the main
  workspace and adjusts on window resizing.
- List entries are grouped semantically by Measurements, Fits & Comparisons,
  Diagnostics, Spray/Secondary Droplets and Export.
- Menus with at least seven entries offer search; long lists are scrollable.
- The same original scientific plot IDs are dispatched; 34 distinct plot IDs
  remain across WCA, HIS, DROP and SPRAY_IMPACT. The retired HIS options remain
  hidden. Existing frame and masked-frame export functions remain available.

### Compatibility

- `option_win` continues to reference the active selector; it is now an in-app
  frame instead of a separate window. Existing Reset, media replacement and
  WLS selector routines may still call `.winfo_exists()` and `.destroy()`.
- Group and action data live in `dropen3/ui/analyze_dropdown.py`.
- Menu colors live in `dropen3/assets/appearance.json`.
- UI strings are in English.

### Verification

Run `py -3.12 -m pytest tests/test_analyze_dropdown_ui.py
 tests/test_analyze_menu_obsolete_options.py
 tests/test_analyze_popup_logo_minfit_regression.py -q` on Windows, then
`py -3.12 -m pytest -q`.

With a loaded/started Hysteresis video, open Analyze: ensure the dropdown is
under the toolbar button, the WLS diagnostic opens its own selector correctly,
Analyze closes on outside click or Escape, and menu items remain in view while
moving/resizing the main window.
