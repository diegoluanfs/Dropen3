# Windows plot and child window placement — border offset fix (v1.3)

## Reported issue

On Windows, `test_plot_window_is_only_centered_once` failed because the expected X
was 203, while `winfo_rootx()` reported 211 (8 px offset). The former was the
requested window-manager placement; the latter is the Tk client area's actual
screen position, which may include native window decorations. A title bar can
also shift the observed Y coordinate.

## Patch

- Child dialogs still use `calculate_child_geometry` to compute their starting
  size and location relative to the application window.
- `position_child_window` schedules a **single** post-map adjustment based on
  actual `winfo_rootx/y`, compensating for native borders instead of weakening
  regression assertions.
- Matplotlib Tk figure windows now use the mapped width/height when available,
  rather than `max(actual, requested)`, because requested dimensions can differ
  from actual dimensions under DPI scaling.
- The correction executes only once per opened window. Moving or resizing a
  window manually does not trigger repeated recentering.
- When near the top/left screen edge, negative native-frame offsets are clamped to zero to avoid Tk reinterpreting them as distances from the opposite screen edge.
- No OpenCV HighGUI or scientific algorithms were changed.

## Validation

- New graphical regression simulates an 8-pixel border and a 31-pixel title bar;
  also simulates a requested figure size larger than the mapped size.
- Confirmed the plot stays where the user moves it after initial positioning.
- Full suite: **246 passed** under Linux/Xvfb using the repository's pytest suite.
- Windows native confirmation is still required, including a repeated `py -3.12 -m pytest -q`.
