# Dropen3 v1.3 — WLS diagnostic menu regression test update

The Analyze UI/UX dropdown moved the chart labels and the routing catalog from `dropen3/ui/layout.py` into `dropen3/ui/analyze_dropdown.py`. The older WLS regression test incorrectly required the literal text `WLS Full Diagnostic Panel` to remain in `layout.py`.

This patch updates only `tests/test_wls_full_diagnostic_panel.py`. It checks that the Hysteresis menu contains exactly one **WLS Full Diagnostic Panel** item (Diagnostics, plot, `HIS_WLS_PAINEL_COMPLETO`) and that the UI dispatches plot items through `self.plot_graph(code)`. The original scientific test assertions remain unchanged.

No production source files or numerical algorithms are changed.
