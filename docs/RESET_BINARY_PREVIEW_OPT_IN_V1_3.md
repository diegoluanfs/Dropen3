# RESET-BINARY-VISIBILITY v1.3 — Reset no longer reopens binary preview

## Problem

Both toolbar **Reset** and the lower **RESET** used `_reset_media_homes()` to close
binary diagnostic windows without disabling the `Show Binary Video` checkbox.
The checkbox was still enabled, so a queued callback could recreate a viewer.
A cached `ultimo_bin_img` could also be picked up by the next visibility change.

## Fix

`MediaHomeMixin._reset_media_homes()` now:

1. Sets the existing `show_binary_var` to `False` **before closing previews**.
2. Clears the binary inspection index and previously selected preview name.
3. Deletes the cached `ultimo_bin_img` mask.
4. Closes the Tk preview and proceeds with the original media-reset behavior.

The reset does not change the default behavior when first choosing a method;
when the variable exists, new method settings reuse its current (unchecked)
value. To reopen a binary video after Reset, the user must explicitly check
**Show Binary Video** during a new analysis.

## Scope

Only the UI reset and its regression tests changed. OpenCV binary masks,
measurement calculations, and continuous playback algorithms are untouched.

## Validation

Run `py -3.12 -m pytest tests/test_reset_binary_visibility.py -v`, then
`py -3.12 -m pytest -q`. Validate both Reset buttons and an in-flight analysis
on native Windows before the next release.
