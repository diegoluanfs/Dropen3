# Dropen3 v1.3 — Binary runtime reconciliation

## Why

The Windows tests showed a mixed runtime state: `on_binary_visibility_changed`
was absent from the imported `dropen3.ui.binary_viewer` module, and the media
replacement did not cancel callbacks. Those functions are present in the latest
coherent version of the two runtime modules. The earlier Tcl-only test patch
changed a test but could not restore outdated application files.

## Patch contents

- `dropen3/ui/binary_viewer.py` — unique Tk binary window, visibility callback,
  video frame-count metadata and current-mask reopening
- `dropen3/workflows/media.py` — validated media switching, silent full reset,
  cancellation of WLS/Impact/playback callbacks, preservation on cancel
- `tests/test_binary_runtime_reconciliation.py` — runtime API compatibility tests
- `scripts/verify_dropen3_runtime.py` — SHA256 and imported-file verification

The runtime source files were obtained from the coherent Hysteresis media-switch
patch. No scientific fitting formulas were modified.

## Install on Windows

From your repository root, back up the two modules **before** extracting the ZIP:

```powershell
$backup = Join-Path $env:TEMP ("dropen3-binary-runtime-backup-" + (Get-Date -Format yyyyMMdd-HHmmss))
New-Item -ItemType Directory -Path $backup | Out-Null
Copy-Item .\dropen3\ui\binary_viewer.py $backup
Copy-Item .\dropen3\workflows\media.py $backup
Expand-Archive -Path "$env:USERPROFILE\Downloads\Dropen3_reconcile_binary_media_runtime_v1_3.zip" -DestinationPath . -Force
py -3.12 scripts\verify_dropen3_runtime.py
py -3.12 -m pytest tests/test_binary_runtime_reconciliation.py tests/test_binary_full_timeline_reopen.py tests/test_binary_singleton_media_replacement.py -v
py -3.12 -m pytest -q
```

If the verification tool reports a wrong import path, do not continue blindly:
check the Python interpreter and active working tree before changing other files.

The GUI behaviors still need Windows testing against an experimental video.
