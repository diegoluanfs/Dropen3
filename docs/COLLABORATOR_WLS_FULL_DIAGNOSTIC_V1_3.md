# Collaborator integration: WLS Full Diagnostic Panel (v1.3)

## Scope and provenance

Reference supplied by the collaborator: `Dropen3_new_2_regress.py`.

- Accept: the **Hysteresis > Analyze > WLS Full Diagnostic Panel**, originally `HIS_WLS_PAINEL_COMPLETO`, and the required weighted-fit point history from **both** WLS workflows (`run_histerese_wls` and `run_histerese_wls_primeiro_frame`).
- Reject: `desenhar_wls_em_binaria` and all added colored tangent lines, contact-point markers or weight dots on the *live* Binary Video. The existing `show_binary_preview()` and binary image display pipeline remain unchanged.
- Reject: replacing the modular application's menus, selection dialogs, dual Home contexts, existing scientific fits, calibration, or media controls with older monolithic versions.

The collaborator report is a separate scientific **visualization** based on the points already selected by the existing `angulo_interno_base_wls()` estimator. It recalculates a diagnostic weighted (WLS) and unweighted (OLS) polynomial for comparison. **It does not feed these diagnostic fits back into the original measurements, tree view, or output files.** The measured contact angles still come from the original estimator.

## Menu and usage

1. Open an actual video using **Hysteresis > WLS** or **Hysteresis > WLS (Pre-deposited Drop)**.
2. Complete the baseline/ROI selection and let the analysis process enough frames to obtain WLS contact points.
3. Open **Analyze > WLS Full Diagnostic Panel**.
4. Choose a measured frame and **Left** or **Right** side; a requested frame with no valid points resolves to the nearest available frame **for that side**.
5. Press **Plot Diagnostic**. The report can be saved with Matplotlib's standard toolbar.

The selection defaults to the latest measured WLS frame, not the collaborator's hard-coded frame 120. Opening the report does not seek or pause the source video, nor overwrite an original/analysis Home frame.

The report contains six panels:

1. **Binary Zoom**: original grayscale binary mask with a contact marker *within the report only*.
2. **WLS Weight Zoom**: sampled contact points colored by exponential distance weight.
3. **Original Frame + Fits**: raw video frame with WLS and OLS curves.
4. **WLS vs. OLS Fit**: diagnostic curve comparison using selected points.
5. **Residuals & Weights**: residuals and weighted penalty by distance.
6. **WLS Weights & Contour**: weight decay and contour Y coordinate.

## Frame accuracy and data isolation

- The stored analysis `frame` is **one-based** like the existing Treeview; independent video decoding uses its **zero-based** index.
- ROI diagnostics preserve both **binary-local** coordinates and **video-global** coordinates (offset by ROI x/y). The report never misplaces ROI points on the original video frame.
- Every selected frame stores WLS-point observations and a **single compressed PNG binary image shared by both sides**. The original (raw) video frame is reopened from disk for the requested frame; it is never cached uncompressed for every observation.
- If a source video was moved or deleted after analysis, the report still shows the cached binary and point/curve plots, while the raw-video panel falls back to plotted points.
- WLS history is reset for each new hysteresis analysis, each successful new media import, and a full application reset. History is filtered by the exact active video path, preventing a previous video's diagnostic from being displayed for another source.
- Long recordings may consume additional RAM as the compressed binary-frame history grows. This is transient, per-analysis data, not a persistent database.

## Scientific constraints

No modifications to `dropen3/science/legacy_methods.py`, the WLS estimator, thresholding rules, contour selection, Otsu mode, scientific outputs, or the existing binary viewer were made. Only diagnostic history collection and display were added around the outputs of the existing estimator.

**Scientific validation still required:** visually inspect source/binary ROI alignment and compare contact angles and diagnostic curves against annotated experimental videos and lab-approved reference outputs on native Windows. This patch is not a scientific validation or endorsement of any claimed fit accuracy.

## Tests

`py -3.12 -m pytest -q`

New tests check both workflows' recording hooks, unchanged binary pixels, left/right record matching, frame indexing, ROI-local versus global coordinates, the six charts, use of central appearance settings, isolation across different video files, and missing-source fallback. The existing scientific differential and source integrity tests remain enabled. Hashes in `docs/interaction_changes.json` were refreshed only for the methods actually changed by this feature.
