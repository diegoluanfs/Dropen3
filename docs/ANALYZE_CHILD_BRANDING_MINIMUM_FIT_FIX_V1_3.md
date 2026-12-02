# Dropen3 v1.3 — Analyze state, child window branding, Minimum Fit Points

## Requested changes

- **Analyze** button uses blue (`OFF`) when Analysis Options is closed and red (`ON`) while the child window exists. Clicking again closes the same menu. The `Destroy` event also resets its state when the user uses X or Escape.
- No logo is displayed immediately before **Home** on the main toolbar. The original logo in the sidebar remains.
- WLS Full Diagnostic Panel — Selection gets the official logo both as its native title-bar icon and as a small, unobtrusive header mark. Analysis Options gets the same header mark. Other configured Tk/CTk child windows get the title-bar icon, reapplied once after CTkToplevel startup on Windows.
- **Minimum Fit Points** slider updates `lbl_min_pontos_val`, the widget actually created by the Hysteresis panel. Calls after the widget was destroyed are ignored safely. The slider's numeric value remains unchanged.

## Invariants

- Do not add a logo to binary/video pixels or scientific figures.
- Do not modify WLS calculations, tangent selection, histograms, or measured values.
- Appearance colors remain configurable in `dropen3/assets/appearance.json`.
- Method-level changes to `setup_ui`, `show_analyze_options`, and `update_min_pontos_fit` are fingerprinted in `docs/interaction_changes.json`.

## Native Windows validation

1. Launch with `py -3.12 -X faulthandler -m dropen3`.
2. Toggle **Analyze** on/off; close Analysis Options with X and Escape; verify red/blue button colors.
3. Open **WLS Full Diagnostic Panel — Selection**; check the logo in the dialog header and native title bar.
4. Adjust **Minimum Fit Points** rapidly, switch workflows, and ensure no Tkinter callback exceptions.
5. Re-run the full pytest suite before building a new Windows exe.
