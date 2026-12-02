# Windows Tk decorated-window positioning test correction (Dropen3 v1.3)

## Symptom observed on Windows / Python 3.12

- `test_real_tk_dialog_and_binary_preview_are_placed_over_parent`: `winfo_rootx()` returned an 8-pixel displacement from the expected toplevel geometry.
- `test_plot_window_is_only_centered_once`: moving a plot to `+110+120` resulted in `winfo_rootx() == 118`, rather than `110`.

These checks compared the client-origin screen position to the requested native-window geometry coordinates. On Windows, window decorations can create different values; `winfo_rootx/y()` and `wm_geometry()` should not be treated as interchangeable.

## Changes

- Use a strict, platform-aware position assertion: either the native window frame or its client origin must match the target (within 2 px for layout rounding).
- When a user moves a figure, capture its **real** client and window-manager geometry before re-branding and verify both stay unchanged.
- Add cases that simulate Windows decorated frames (8 px X, 31 px Y), client-centered frames, and Linux's matching coordinates.
- Add a negative test proving that a genuinely misplaced child still fails validation.
- Do not modify the application's window-placement logic, algorithms, or image rendering.

## Test on Windows

```powershell
py -3.12 -m pytest tests/test_child_placement_and_binary_menu.py -v
py -3.12 -m pytest -q
```

## Validation in this environment

Full Linux/Xvfb suite: **250 passed**. Native Windows validation must be executed on the user's machine.
