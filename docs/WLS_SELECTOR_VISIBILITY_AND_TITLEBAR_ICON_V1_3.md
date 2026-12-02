# Dropen3 v1.3 — WLS Selector Window and Child Icon Correction

## User-visible corrections

- The **Analysis Options** window displays **Select Chart Type** without a decorative logo in the content area. The Dropen3 identity remains in the **native window title-bar icon**.
- **WLS Full Diagnostic Panel — Selection** displays a text-only heading and uses the same title-bar icon.
- Choosing **WLS Full Diagnostic Panel** closes the always-on-top **Analysis Options** popup first, preventing the selector from opening **behind** it on Windows.
- The selector window is explicitly owned by the application, presented after native Tk/CTk initialization, and given keyboard focus. Reopening WLS brings an existing selector forward rather than stacking duplicate windows.
- The application releases the selector reference on Cancel, Escape, the window-manager close button, or Plot Diagnostic.
- With no WLS history, the warning now targets the main window after the topmost Analyze menu closes, so the message cannot hide behind that menu.

## Unchanged

- Analysis, plotting formulas, WLS history format, plotting legends, chart data and all binary preview pixels.
- Parent window's sidebar logo and native title-bar icon.
- Analyze button color state (red while its options window is open, blue after closing).

## Validation

- Full pytest suite: **203 passed** on Linux/Python 3.13.
- Focused tests simulate the topmost menu, popup ownership, relaunch, and Cancel / window close.
- Optional `tests/smoke_wls_selector_tk.py` verifies mapping and persistence of the native Tk selector in a graphical environment (tested under Xvfb).
- Requires final confirmation on native Windows/Python 3.12, particularly child-window icon behavior and WLS popup focus.
