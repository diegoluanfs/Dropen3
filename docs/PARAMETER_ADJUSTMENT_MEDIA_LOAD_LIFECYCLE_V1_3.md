# Parameter adjustment lifecycle — Dropen3 v1.3

## Symptom

After choosing an analysis method and loading a different video, the
**Parameter adjustment** sidebar sometimes disappeared. Accepting the already
loaded video usually kept it visible.

## Cause

The method buttons in `LayoutMixin.show_sub_menu()` first create their
method-specific parameter panel and then call `_run_selected_method()`.
`MediaMixin.get_or_load_media()` performs a complete session reset after a
new video is accepted. The reset previously destroyed `ajustes_container`,
including the new panel created moments earlier. Hysteresis subsequently
rebuilds the panel after frame/ROI selection succeeds, but Drop Impact does
not consistently recreate it. This explains the different behavior between
reusing a video and accepting another one.

## Correction

`_run_selected_method()` now marks the brief lifecycle during which the
method's just-created controls must survive an accepted media switch.
`_reset_session_for_new_media()` continues to clear scientific captures,
callbacks, cached binary images, WLS history, measurements and old video
state, but preserves the active method's parameter panel during that launch.
It still removes obsolete panels when media is changed outside a method
launch (such as standalone Import), and the flag is restored even if setup
is canceled or raises an exception.

No scientific calculation was changed.

## Verification

```powershell
py -3.12 .\scripts\verify_parameter_adjustment_runtime.py
py -3.12 -m pytest tests/test_parameter_adjustment_media_lifecycle.py -v
py -3.12 -m pytest -q
```

Manually test **Hysteresis → Weighted Least Squares** and
**Drop Impact → Interfacial Baseline Method** by choosing a new video rather
than reusing the loaded one. `Parameter adjustment` must remain on the sidebar
through video selection and must not disappear once analysis starts.

If the user cancels video selection, the existing session must remain intact.
After standalone Import or explicit Reset, old method-specific controls can
be discarded until a method is selected again.
