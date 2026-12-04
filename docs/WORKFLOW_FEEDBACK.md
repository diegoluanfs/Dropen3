# Workflow feedback and reset confirmation

- After dismissing the existing missing-method warning, the visible method group buttons receive three subtle border pulses (450 ms on/off). If the researcher is already in a submenu, only its visible scientific method buttons are highlighted. No sidebar navigation or selection is triggered. Original borders are restored and the existing fill, hover colors, geometry and terminology are unchanged.
- A repeat warning replaces the current pulse session. Destroyed buttons are ignored and the menu destroy event cancels scheduled callbacks.
- Both main-window Reset controls require explicit Yes (default No). The existing toolbar confirmation is preserved when installed. The original `reset_analysis` and `reset_all` implementations remain unmodified; internal calls and Restart/Fit are unaffected.
- This patch changes only the guarded UI callbacks and missing-method branch. It verifies the existing source hashes before updating the interaction manifest. No analysis routines or scientific formulas are changed.
