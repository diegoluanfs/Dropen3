# Scientific Plot Lifecycle & Stability

## Scope

A synchronous plot request has its own figure ownership boundary. Interactive
rendering is disabled during construction. Only figures created during that
request can be discarded. Empty provisional figures are never displayed;
failed requests release all their new figures, including on early returns.
Previously opened charts are not closed or shown again. Rendering happens
before the new manager is displayed; `pyplot.show()` is not called globally.
The interactive setting is restored after the request.

`ActionsMixin.plot_graph` validates the plot code, excludes Spray Complete from
its initial generic figure creation, and uses the lifecycle for all conventional
and secondary views. Legacy pyplot branches may still construct a hidden
provisional figure before validating data; the lifecycle releases it before
any display on every unsuccessful exit. The two insufficient-fit console
notices are now UI warnings. Scientific plot branches are checked by the
installer for AST equivalence, except these two notification changes and the
new histogram branch. No workflow/measurement routines are rewritten.

`WCA_HIST` previously had no corresponding branch. Its new descriptive
histogram uses the existing average-angle column (index 3), just as WCA_EVO
uses it; finite values only, 20 bins consistent with the existing droplet
histograms, counts of measurements. It neither recalculates angles nor edits
the Data Table. This is a new visualization policy, not a verified restoration
of a historical implementation.

The secondary builder and WLS figure builder also own their intermediate
figures when called directly. A completed WLS figure is returned without being
shown. The WLS selector's deferred callback owns the actual display request;
it retains the selector if rendering fails. Existing panels, fits, data,
labels, and appearance settings are unchanged.

## Verification

Run `python -m pytest tests/test_plot_lifecycle.py tests/test_beta_spray_time_origin.py tests/test_structural_integrity.py -v`, then the full suite.
The new suite includes synthetic valid/invalid inputs for each conventional
and secondary chart, repeated requests, previously open charts, histogram
counts, reference lines without measurements, and injected failures. The WLS
regressions exercise the real builder in the local checkout. The existing
collaborator threshold test locates the same AST branch recursively inside the
ownership scope without weakening scientific assertions.

The installer checks the existing plot_graph method SHA-256 and verifies that
all other methods and the existing numerical branches are unchanged. Backup
files are stored under `.git/dropen3-patches/`. It supports `--check` (no write)
and is idempotent. Native Windows/Linux GUI testing is still required. No
changes are made to the scientific legacy reference or packaging scripts.
