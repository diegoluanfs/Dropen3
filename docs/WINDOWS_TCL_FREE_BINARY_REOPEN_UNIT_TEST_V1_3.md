# Dropen3 v1.3 — Tcl-free binary preview reopening unit test

## Symptom

Running the complete suite on Windows Python 3.12 intermittently failed in
`test_reenable_displays_latest_scientific_mask_without_restarting_capture`
when `tk.BooleanVar(master=tk.Tcl(), value=True)` attempted to initialize the
Tcl interpreter:

```
_tkinter.TclError: Can't find a usable init.tcl ... couldn't read file ... No error
```

The focused tests for changing video and singleton binary preview passed.

## Change

The affected test uses a fake `TkBinaryViewer` and checks only whether the
`Show Binary Video` switch closes and reopens the latest cached mask at the
current scientific capture position. It needs only a state holder providing
`get()` and `set()`. It now uses an in-memory `BooleanFlag`, removing the
unnecessary Tcl interpreter initialization from that unit test.

This change does **not** alter the production Tkinter widget. The same file
retains `test_full_video_slider_and_reopen_on_real_tk_windows` as a separate
integration test with a real Tk root and BooleanVar.

## Files

- `tests/test_binary_full_timeline_reopen.py`: one test changed, no production code.
- `docs/WINDOWS_TCL_FREE_BINARY_REOPEN_UNIT_TEST_V1_3.md`: explanation.

## Windows validation

```
py -3.12 -m pytest tests/test_binary_full_timeline_reopen.py -v
py -3.12 -m pytest tests/test_binary_singleton_media_replacement.py -v
py -3.12 -m pytest -q
```

If *other* independent Tk tests still raise an `init.tcl` error on Windows, check
Tcl/Tk installation and environment (e.g. `TCL_LIBRARY`, `TK_LIBRARY`) rather
than disabling the graphical integration tests.
