# Dropen3 v1.3 — incremental UI controls patch

Apply over the most recent Dropen3 modular codebase containing the unified
analysis button and synced Tk binary viewer.

This ZIP includes only changed files. Extract it at the root of the repository
with `Expand-Archive -Force` so paths like `dropen3/ui/media_home.py` are retained.

Changes:
- Continue Analysis now uses the same green as Start Analysis.
- Closing the binary preview with X/Close/Esc clears Show Binary Video.
- A pending analysis tick cannot reopen the unchecked preview.
- Original Home media controls (`<- A`, `START`, `D ->`) turn gray and
  become disabled in Analysis Home; the original Home restores them.
- No scientific algorithms were edited.

Validation: Python 3.13 in a Linux virtual graphical session, 270 tests passed.
Run `py -3.12 -m pytest -q` and manually test the GUI on Windows before release.

For details see `docs/CONTINUE_BINARY_CLOSE_HOME_ONLY_CONTROLS_V1_3.md`.
