# Dropen3 v1.3 — Global Droplet Tracking as an internal feature

## Change

The `Global Droplet Tracking (Hungarian)` checkbox is no longer shown in **Drop Impact → Parameter adjustment** when the active mode is `SPRAY_IMPACT`.

The application still initializes `spray_global_matching` to `True` by default for spray analysis. `ImpactMixin` continues to call the original `associate_global_droplets` Hungarian association routine. No scientific computations, tracking thresholds, or trajectories were modified by this patch.

The user-facing controls in the parameter panel retain their existing behavior. This patch does not delete the legacy matching implementation; it merely removes the option to toggle between the algorithms in the UI.

## Compatibility

- Apply over the latest Dropen3 v1.3 project containing `spray_global_matching` in `dropen3/ui/settings.py`.
- Changes: `settings.py`, `docs/interaction_changes.json`, this document and a regression test.
- If the user previously selected the legacy algorithm within the same running process, restart the application after applying the patch; new launches use the default global tracker.

## Verify

```powershell
py -3.12 -m pytest tests/test_global_tracking_hidden.py tests/test_structural_integrity.py -q
py -3.12 -m pytest -q
```
