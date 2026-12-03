# Dropen3 v1.3 — Binary preview / Reset / manifest layer repair

## What broke

The Windows installation contains mixed versions of three files, even after
`binary_viewer.py` and `media.py` were reconciled. The log reports:

- `_display_video_index` absent on `TkBinaryViewer` (source-video timeline)
- `total_frames` absent on the real Tk binary viewer
- `_reset_media_homes()` closing binary windows before unchecking Show Binary Video
- `mostrar_ajustes_histerese` hash recorded as `b711c513...` although its source is `afa4a8d0...`

## Files restored

- `dropen3/ui/tk_binary_viewer.py` — latest complete source-video timeline + close/reopen behavior; live preview stays Tk-only
- `dropen3/ui/media_home.py` — Reset unchecks before close and clears cached mask/name
- `docs/interaction_changes.json` — traceable fingerprint for the current `mostrar_ajustes_histerese` method
- `scripts/verify_dropen3_binary_layers.py` — checks source hashes and compatibility contract

The patch deliberately does not replace any scientific formulas, the latest
`binary_viewer.py`, `media.py`, or the unit tests. It must be used **after**
`Dropen3_reconcile_binary_media_runtime_v1_3.zip`.

## Windows PowerShell

```powershell
cd C:\Users\diego\Desktop\projetos\dropen3
$backup = Join-Path $env:TEMP ("dropen3-layers-backup-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Path $backup -Force | Out-Null
Copy-Item .\dropen3\ui\tk_binary_viewer.py "$backup\tk_binary_viewer.py"
Copy-Item .\dropen3\ui\media_home.py "$backup\media_home.py"
Copy-Item .\docs\interaction_changes.json "$backup\interaction_changes.json"
Expand-Archive -Path "$env:USERPROFILE\Downloads\Dropen3_repair_binary_timeline_reset_manifest_v1_3.zip" -DestinationPath . -Force
py -3.12 .\scripts\verify_dropen3_runtime.py
py -3.12 .\scripts\verify_dropen3_binary_layers.py
py -3.12 -m pytest tests/test_binary_full_timeline_reopen.py tests/test_reset_binary_visibility.py tests/test_binary_singleton_media_replacement.py tests/test_structural_integrity.py -q
py -3.12 -m pytest -q
```

This patch is built from the previously tested source snapshots. It was tested
against a reconstructed copy of the repository; native Windows GUI verification
is still required.
