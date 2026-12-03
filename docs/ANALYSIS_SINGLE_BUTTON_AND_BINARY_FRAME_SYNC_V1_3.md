# Dropen3 v1.3 — unified analysis control and synchronized binary inspection

## Scope

This is a user-interface and playback-coordination change. **No scientific estimator, segmentation formula, WLS weight, calibration or result-table computation has been modified.**

### One analysis control

The previous `Start Analysis` and `Pause Analysis` buttons are replaced by a single stateful button (`btn_start_an`):

| Workflow state | Label | Color | Action |
| --- | --- | --- | --- |
| No accepted media | START ANALYSIS | Gray (disabled) | None |
| Media ready; analysis not running | START ANALYSIS | Green | Start selected method |
| Analysis running | PAUSE ANALYSIS | Red | Pause current loop |
| Analysis paused | CONTINUE ANALYSIS | Blue | Resume current loop without creating a second callback chain |

Button colors are configured in `dropen3/assets/appearance.json`. The existing `Restart` and `Reset` controls remain separate. Starting an analysis automatically from a method uses the same state transitions.

### Synchronized binary-frame navigation

The Tk binary viewer now retains the **actual frame ID obtained from the scientific VideoCapture**, rather than treating the index of its bounded mask history as a video frame number.

- When the user selects Previous/Next or drags the binary frame slider, a running analysis is paused.
- The main application switches to Analysis Home and displays the **source video frame with the same frame number** using a separate, read-only decoder. The binary window shows the corresponding mask already in its history.
- The scientific decoder/cursor, data table, measurement history, and WLS parameters **do not move or change** during inspection.
- `Live` returns the binary window and main preview to the latest processed frame. `Continue Analysis` returns both views to the processing frontier and resumes using the existing scheduled loop.
- If the requested frame cannot be decoded, the binary viewer falls back to Live instead of leaving mismatched frames side by side.
- Paused polls that redisplay the same decoded frame ID do not create duplicate history entries. Reusing a NumPy array for a genuinely different decoded frame still creates a new entry.
- Reset, media replacement, restart, and viewer closure release inspection-only resources. Restart creates a fresh binary history.

**Scientific integrity note:** historical inspection displays the *original source image* in Analysis Home, not a new re-computation of old scientific overlays. The chosen historical frame is strictly read-only. Continuing resumes from the next unprocessed scientific frame, **not** from the earlier inspected frame; use Restart to intentionally start a new analysis from frame zero.

The legacy OpenCV HighGUI selection dialogs are unchanged. The continuous binary preview remains Tk-native and does not invoke `cv2.waitKeyEx`.

## Verification

```powershell
py -3.12 -m pytest -q
py -3.12 -X faulthandler -m dropen3
```

Manual Windows checks:

1. Start with no media; confirm the analysis control is disabled/gray.
2. Import a valid video, choose a method and confirm the green Start state.
3. Start an analysis (or let a method start it automatically); confirm red Pause.
4. Click Pause; confirm blue Continue and no new measurement rows.
5. Browse backward/forward in the binary window; confirm the source frame in Analysis Home matches the selected mask's frame ID.
6. Click Continue; confirm the scientific processing frontier is resumed and the binary viewer follows the latest mask.
7. Repeat for WLS Hysteresis, pre-deposited WLS, and Drop Impact, testing long recordings and window resizing.
8. Repeat with Reset and Restart to verify the old binary history does not leak into the next run.

The automated test suite passed in a Linux virtual graphical desktop. A native Windows run with real scientific videos remains necessary before release.
