# Automatic masked panel defaults

Applies to both WLS hysteresis methods and all three impact methods. The export panel is initialized from the current video metadata and session. No scientific calculations are modified.

- Up to six suggested images, respecting the existing panel size limit. WLS uses actual measured cache IDs; Spray uses actual annotated PNG IDs; Envelope-Diameter and Interfacial Baseline retain the legacy renderer's physical video range (including its existing fallback). For gaps, default to target times corresponding to existing IDs rather than inventing measurements.
- WLS defaults to the first measured frame as time zero. Impact defaults to the existing impact reference when valid. Acquisition FPS comes from the WLS cache or impact `params['dt']`; file FPS is a labelled fallback requiring confirmation before export. Unknown FPS must be supplied by the researcher.
- Default time unit is seconds for WLS and milliseconds for impact. Full-frame ROI; all overlay flags enabled. Target/Actual/Frame badge and all export formats remain unchanged.
- Reset defaults explicitly rereads metadata and the current session's cache. It restores the suggested settings, including ROI and overlay flags. Refresh selection information, editing fields, switching mode/origin, and expanding/collapsing Advanced settings never rewrite manual values. The explicit Fit rows button only adjusts the rows when clicked. Export calibration is not written back into the analysis settings.
- Basic settings remain visible; calibration, detailed timing information, ROI and overlays are in the initially collapsed Advanced settings. Frame selection retains the relative/absolute origin controls and the active reference. The compact video summary and validation messages remain visible.
- No unmeasured-frame fallback is added to WLS or Spray. Missing frames, invalid inputs and unsupported ranges still block export. Metadata cannot prove the acquisition speed of a slow-motion file. If no valid measurements are available, run analysis first; if a single frame exceeds the memory limit, crop it manually.

Install only after the previous Timing UX patch. The installer checks exact normalized source hashes, preserves unrelated files, backs up originals in `.git/dropen3-patches`, and is idempotent.
