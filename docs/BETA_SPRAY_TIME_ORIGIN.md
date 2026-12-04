# Beta vs Time (Complete): Spray time origin

For `DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY`, retain the existing numeric conversion and missing-value filter. Trim only the prefix before the first nonzero spreading factor (beta), then apply the existing `t - t[0]` normalization. Compute the existing peak, phase boundaries and annotations after trimming. Later zero measurements remain in the chart, as do time gaps and original beta values. If no nonzero measurement exists, report a warning instead of plotting a meaningless curve.

This is a plot-only adjustment. No changes to the Data Table, acquisition FPS, physical measurements, secondary droplet tracking, Baseline chart, other charts or scientific processing. The existing peak-selection rule and axis limits are retained. Time is displayed in seconds.

The installer verifies the existing plot_graph source hash against the interaction manifest, proves the source AST differs only by the intended insertion, updates the hash, and backs up changed files under `.git/dropen3-patches/`. Use `--check` before installation.

Run `python -m pytest tests/test_beta_spray_time_origin.py tests/test_structural_integrity.py -v` and then the complete suite.
