# Dropen3 v1.3 — Shared appearance configuration

All application-facing text is in English. Fonts, label sizes, chart dimensions,
video instructions and toolbar text share one editable JSON file:

`dropen3/assets/appearance.json`

## Configuration groups

- `interface`: Tk/CustomTkinter font family and role sizes (`brand`, `dialog_title`,
  `panel_title`, `section_title`, `body`, `small`, `caption`, `tooltip`,
  `button`, `entry`, `table`, and `table_row_height`). These are used by the
  main window, settings, analysis dialogs and table headings.
- `charts`: font family, plot width/height, stacked-panel height, title and axis
  fonts, tick marks, legends, chart annotations, panel-frame annotations and
  export DPI. Hysteresis, Drop Impact, Spray and Static Angle use the same roles.
- `video`: instruction banner, toolbar button, and frame-counter font scales.
  The banner remains outside the scientific image pixels.

The JSON is validated on loading. Incorrect types, missing roles or invalid
non-positive sizes produce an explanatory error instead of silently changing
measurements. Scientific parameter defaults and formulae are **not** stored
here and have not been changed by this patch.

## Editing appearance

When running from source, edit the JSON and restart Dropen3:

```powershell
py -3.12 -m pytest -q
py -3.12 -m dropen3
```

The Windows executable bundles the default JSON as an application resource.
Do not modify the `_internal` directory after packaging. To use an external
copy as a future user preference file, set `DROPEN3_APPEARANCE_FILE` before
launching (a full JSON with the same schema is required):

```powershell
New-Item -ItemType Directory "$env:APPDATA\Dropen3" -Force | Out-Null
Copy-Item .\dropen3\assets\appearance.json "$env:APPDATA\Dropen3\appearance.json"
$env:DROPEN3_APPEARANCE_FILE = "$env:APPDATA\Dropen3\appearance.json"
py -3.12 -m dropen3
```

The same environment variable can be used with `Dropen3.exe` once the new
Windows build is created. A future Preferences screen can edit that file and
call `dropen3.ui.appearance.reload_appearance()`. Already-created widgets need
explicit updating or reopening; currently changes take effect on application
restart. The configuration does not affect tracking, thresholds, data values,
contact angle calculations or physical models.

## Packaging and validation

`pyproject.toml` includes the JSON in Python distributions, and
`packaging/windows/build_windows.ps1` includes it in the PyInstaller payload.
`create_release.py` treats it as required and checks it during the launcher's
fast integrity preflight, including repair archive construction. Tests cover
schema overrides, widget defaults, plot data invariance, style consistency,
packaging, and scientific source fingerprints.

This patch was regression-tested with Python 3.13 on Linux. It requires a
separate Windows Python 3.12 GUI smoke test before shipping an executable.
