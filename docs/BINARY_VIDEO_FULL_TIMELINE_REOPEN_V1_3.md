# Dropen3 v1.3 — Binary video full timeline and reopening position

## Intended behavior

- The binary window displays the source video's full frame count, using the same zero-based frame ruler as the WLS frame selector. For a 1,000-frame video, source frame 271 (one-based decoder frame ID) is displayed at slider position 270 of 999.
- A finite in-memory cache (up to 120 masks, capped by 64 MiB) is **not** the video's duration. Its eviction does not reset the slider count or frame position.
- The slider spans the full video's timeline. Previous/Next and slider inspection remain **read-only over masks already computed**. Seeking to an unprocessed/evicted source frame uses the nearest available cached mask; it does not silently process a new frame or rewind the scientific decoder.
- Close/X/Esc disables `Show Binary Video`. Checking it again immediately presents `ultimo_bin_img` at the decoder's current source-frame position, even when the analysis is paused; the viewer is not reset to frame zero. The existing periodic analysis callbacks continue to update the preview normally once running.
- Toggling the checkbox does not alter measurement records, scientific frame cursors, masks, or WLS algorithms. Reset clears the last remembered preview name so a new video cannot reopen a stale preview.
- The binary preview stays in Tkinter. No HighGUI event loop is added.

## Implementation

- `dropen3/ui/binary_viewer.py`: obtain `CAP_PROP_FRAME_COUNT` and `CAP_PROP_POS_FRAMES` from the matching analysis capture, with independent-source metadata fallback. Remember the latest binary-viewer name and expose an immediate toggle handler.
- `dropen3/ui/tk_binary_viewer.py`: store `total_frames`, map 1-based OpenCV IDs to the zero-based slider, and select only available cached masks when scrubbing the full ruler.
- `dropen3/ui/settings.py`: connect both Hysteresis and Impact Show Binary Video checkboxes to the same toggle handler.
- `dropen3/ui/media_home.py`: forget a previous video's binary window name during reset.
- `docs/interaction_changes.json`: register the new presentation-only checkbox behavior in the integrity hashes without modifying the baseline scientific source.

## Verification

Run the regression and complete test suites:

```powershell
py -3.12 -m pytest tests/test_binary_full_timeline_reopen.py -v
py -3.12 -m pytest -q
py -3.12 -X faulthandler -m dropen3
```

In Windows, test a long video, pause, close the binary window with X, enable Show Binary Video, and verify both the total number of source frames and the current frame match the main analysis. Reconfirm both Hysteresis WLS and Drop Impact WLS.
