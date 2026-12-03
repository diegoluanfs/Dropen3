# Dropen3 v1.3 — Windows test source UTF-8 decode fix

## Problem
On Windows/Python 3.12, `Path.read_text()` without an explicit encoding uses the locale default (often cp1252). Source files `dropen3/ui/layout.py` and `dropen3/ui/actions.py` contain UTF-8 sequences that cp1252 cannot decode, causing `UnicodeDecodeError` in two regression tests.

## Change
Only `tests/test_unified_analysis_binary_frame_sync.py` is changed: both source-inspection `read_text` calls explicitly pass `encoding="utf-8"`.

This patch does not change application behavior, Tkinter, video processing, scientific algorithms, or playback/synchronization logic.

## Validation
- Focused: 9 passed
- Full with virtual graphical display: 262 passed
- Full without display: 250 passed, 12 skipped

## Windows
```powershell
Expand-Archive -Path "$env:USERPROFILE\Downloads\Dropen3_fix_Windows_utf8_test_read_text_v1_3.zip" -DestinationPath . -Force
py -3.12 -m pytest tests/test_unified_analysis_binary_frame_sync.py -v
py -3.12 -m pytest -q
```
