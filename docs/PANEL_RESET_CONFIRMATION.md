# Panel reset confirmation

All source-video and masked-frame exporters ask for confirmation before Reset defaults. The warning is attached to the current export window and defaults to No. Declining or closing the confirmation leaves the form unchanged, including unsynchronized target text, crop, annotation flags, frame-number visibility and expanded settings. Confirming restores existing adaptive defaults and retains the active selection mode. Opening the panel does not prompt. No additional permanent UI controls or scientific computations were added.

Regression tests drive the six export callback paths and check both selection modes, cancel and confirm. A real CustomTkinter window regression also checks cancellation when a graphical environment is available.
