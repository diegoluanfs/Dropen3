# Dropen3 v1.3 — Binary preview: toolbar only, no instruction band

The live binary preview for Hysteresis and Drop Impact does **not** show the
instructional banner used in the manual `Config WLS: Frame` dialog.

Vertical layout: **toolbar → binary image → frame navigation slider**.
The toolbar uses the same shared painter and button styling as `Config WLS: Frame`.
Buttons remain visible during resize; there is no `Controls/F2` toggle.
The window continues to use Tkinter, without OpenCV HighGUI event pumping.

No image mask, scientific computation, or existing manual stage selection dialog
is changed. The minimum Tk binary window height is 380 px.

Tests: `tests/test_binary_menu_matches_wls_frame.py`,
`tests/test_binary_tk_stability.py`, and
`tests/test_child_placement_and_binary_menu.py`.
