# Dropen3 v1.3 — Binary preview top banner visibility

## Reported regression

The live binary window showed the action-button list without the expected
instruction band above it. The previous Tk preview had both widgets, but used
mixed `pack`-managed rows and repeatedly repacked its image viewport. That
arrangement did not explicitly reserve a fixed row for the instruction band.

## Presentation-only correction

- Put the **instruction banner** in grid row 0 and the **menu buttons** in row 1.
- Give only the **binary-image viewport** (row 2) the stretchable height.
- Keep the **frame seek slider** in fixed row 3.
- Enforce a 380 × 430 logical-pixel minimum, so the banner, wrapped buttons,
  image, and slider remain accessible even when the user attempts to shrink it.
- Continue to render instructions with the existing `draw_guidance` used by
  `Config WLS: Frame`; do not add logos or change scientific image pixels.
- Preserve the Tk-only event loop (no HighGUI `waitKeyEx` inside analysis).

## Validation

`test_instruction_banner_remains_above_buttons_after_resize` checks the
geometry ordering and actual rendered RGB banner pixels including green text,
at several widths and heights, including an attempted resize below minimum.

```powershell
py -3.12 -m pytest tests/test_binary_menu_matches_wls_frame.py -v
py -3.12 -m pytest -q
```

Native Win32 layout still requires user confirmation on actual displays.
