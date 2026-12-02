# Dropen3 v1.3 — WLS Tangent Points / Restart regression fix

## Diagnosis

Before this patch, `ActionsMixin.restart_video()` cleared the measurement table
but **did not clear `wls_historico`**. If the user changed **Tangent Points**
and restarted the same video, the new run appended a second record for the same
video, frame and side. The diagnostic selector (`_choose_record`) selected the
**earliest** matching record on equal frame distance, so the panel displayed
obsolete point selections and obsolete WLS/OLS diagnostics. That can look
exactly as if changing the slider had no effect.

The Hysteresis WLS algorithms already fetch `n_pontos_tangente_val` on every
processed frame, but the playback `after()` callback IDs were not tracked. A
prior WLS loop could remain scheduled after a restart, creating another source
of stale or overlapping analysis frames.

## Fix

- Clear WLS history and the previous binary preview on an intentional WLS
  analysis restart, preserving the selected Tangent Points value.
- Cancel/invalidate the prior scheduled WLS tick and schedule exactly one new
  tick for both **WLS** and **WLS (Pre-deposited Drop)**.
- Make the Tangent Points slider discrete (5–100 in steps of 1).
- Replace duplicate observations for the same video+frame rather than keeping
  previous measurements in the diagnostic history.
- Record **requested** and **actual used** point counts per selected frame and
  display these counts in the WLS Full Diagnostic Panel. The actual number can
  be smaller than requested if the segmented contour does not have enough
  usable points near the contact line.

## Preserved boundaries

The scientific function `angulo_interno_base_wls` is byte-for-byte unchanged.
Video source, Home/Analysis Home, binary viewer, frame controls, and scientific
angle/fit calculation formulas are not modified. The UI does **not** edit
previous measurements retroactively; a restart reprocesses the source video.

## Verification

`python -m pytest -q` — 197 passed in the Linux/headless test environment.
Regression coverage includes both WLS methods, the Restart cache lifecycle,
stale callback invalidation, same-frame diagnostic replacement, points count
metadata, and a synthetic contour for which 5 vs 60 points produces different
scientific outputs. Windows GUI and lab video verification remain necessary.
