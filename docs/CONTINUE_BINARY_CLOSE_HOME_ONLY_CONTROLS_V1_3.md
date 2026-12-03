# Dropen3 v1.3 — Analysis playback colors, binary close, and original Home controls

## Scope

Presentation and navigation lifecycle only. **No numerical methods, frame processing, WLS parameters, scientific captures, binary masks, or scientific measurements were modified.**

### Unified analysis button

| Analysis state | Label | Color token |
| --- | --- | --- |
| Accepted media, not started | `START ANALYSIS` | `analysis_start_color` — `#28a745` |
| Processing | `PAUSE ANALYSIS` | `analysis_pause_color` — `#c62828` |
| Paused, resumable | `CONTINUE ANALYSIS` | `analysis_continue_color` — `#28a745` |

The disabled state remains gray. Start and Continue share the green foreground and hover colors; tokens remain editable in `dropen3/assets/appearance.json`.

### Closing a live binary window

A manual close through the native **X**, the window's **Close** action, or **Esc**:

1. Sets the existing `show_binary_var` BooleanVar to `False`, unchecking **Show Binary Video**.
2. Closes the binary preview window(s) and cancels pending Tk rendering callbacks.
3. Prevents queued and subsequent analysis frames from recreating a binary preview while the BooleanVar is false.
4. Allows the preview again only after the user checks **Show Binary Video**. The next eligible processing/preview update opens it; the analysis calculation itself never stops.

By contrast, internal window teardown (e.g. **Reset** or switching analysis methods) calls the original `close()` and does **not** modify the user's preference. The visualizer remains Tk-based; no HighGUI event loop is introduced.

### Original Home-only playback controls

**← A**, **START**, **D →** are enabled when accepted media is shown on the original **Home** and disabled/gray in **Analysis Home**, regardless of whether the analysis is paused, running, or completed. Switching contexts immediately refreshes the button colors and enabled states.

Calling the three button handlers directly while **Analysis Home** is active is also a no-op, preventing accidental movement of the analysis cursor. The A/D navigation shortcuts follow the same rule. The separate scientific **START / PAUSE / CONTINUE ANALYSIS** button and analysis-inspection slider remain independent.

### Validation

Regression checks cover colors, state transitions, checkbox opt-out, pending binary callbacks, native Tk window closure/reopening, three disabled Home-only buttons, direct handler no-ops, keyboard shortcuts, and source hash traceability. GUI verification was performed with a virtual Linux display; final appearance/interaction should be checked in the target Windows 3.12 environment.

## Windows application

Apply ZIP at repository root, keeping the directory structure:

```powershell
cd C:\Users\diego\Desktop\projetos\dropen3
Expand-Archive -Path "$env:USERPROFILE\Downloads\Dropen3_continue_green_binary_X_home_only_controls_v1_3.zip" -DestinationPath . -Force
py -3.12 -m pytest -q
py -3.12 -X faulthandler -m dropen3
```
