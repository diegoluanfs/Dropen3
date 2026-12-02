# Dropen3 v1.3 — Independent Original and Analysis Views

## User interface

- **Home** (left of the separator): opens the original, unmodified image or video used as input. Its video capture, frame index, playback callback, and zoom/pan settings are independent from those of the analysis.
- **Analysis Home** (immediately after `|`): returns to the latest frame produced by the selected analysis. It does not clear measurements or restart the scientific pipeline.
- **Import**: selects a new file and resets the two presentation contexts to that file.
- **Reset**: clears the session as before, including the two presentation contexts.

When the original viewer is open, frame controls (`A`, `D`, arrow keys, slider and Start/Pause) operate on the original file. Analysis continues to update its own preview, even when the source is visible. Switching views does not change the analysis capture position or results.

## Important limitation

The analysis preview retains **the latest processed frame**, not a fully encoded second video or a historical collection of all processed frames. `Analysis Home` is a view switch, **not** a replay or an analysis reset. The original video can be played and scrubbed independently; replaying already-processed annotated output would require a separate recording feature.

## Technical implementation

- `dropen3/ui/media_home.py`: source-media ownership, independent `cv2.VideoCapture`, source playback scheduling, two presentation contexts and independent zoom states.
- `dropen3/workflows/media.py`: forwards source playback commands to the independent capture while preserving existing analysis preview handling.
- `dropen3/ui/viewport.py`: keeps the original input separate from the most recently analyzed frame; prevents background analysis frames from replacing the current original view.
- `dropen3/ui/layout.py`: adds the second Home action after the separator and reduces toolbar button widths to avoid overflow.
- `dropen3/ui/actions.py`: closes the extra source capture on full reset.
- `docs/interaction_changes.json`: records the adapted legacy entry points and source digests.

## Validation

Run `py -3.12 -m pytest -q` in the project root before generating a release. Tests cover independent source/analysis frame state, switching while analysis is active, source playback callbacks, and original-image preservation. A native Windows interaction test is still required before building and publishing the `.exe`.
