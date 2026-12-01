# Dropen3 collaborator full integration — v1.3

## Inputs and provenance

- Collaborator reference: `Dropen3_new_2.py`, SHA-256 `f7dba26f29d83776a2d7d34e76fd3150e16a90323c02bb6beb01958755929751`.
- Immutable baseline monolith: `legacy/Dropen3_new.py`, SHA-256 `17cff646fb974270956df56a3588655c26e029eb9b17fe54716652dc4acf7659`.
- The collaborator/reference comparison found semantic changes in two original application methods (`plot_graph` and `processar_frame_simultaneo`) and the additional `linear_sum_assignment` import. It did **not** require replacing the modular app with the collaborator monolith.
- All five modified plotting branches were transplanted into `dropen3/ui/actions.py` and checked for differences against the collaborator's AST. The only differences in their statements are the necessary translations of user-facing Portuguese messages to English.

## Integrated, enabled by default

| Area | New behavior | Primary module |
|---|---|---|
| Spray matching | Rectangular minimum-cost Hungarian assignment followed by 45 px cutoff, persistent matched IDs, new IDs for unmatched detections | `dropen3/workflows/spray_tracking.py`; `dropen3/workflows/impact.py` |
| Spray size distribution | One maximum positive diameter in mm per tracked ID, rather than repeated frame observations | `DROP_DROPLET_DIST`, `dropen3/ui/actions.py` |
| Secondary droplet histogram | One maximum diameter in mm per ID | `SECONDARY_HISTOGRAM`, `dropen3/ui/actions.py` |
| Secondary droplet time series | Distinct diameter-versus-time line for each stable ID, sorted by time | `SECONDARY_DIAM_TIME`, `dropen3/ui/actions.py` |
| Hysteresis regime segmentation | Filtered analysis (`HIS_ANG_DIA_FIT_FILTER`) uses collaborator threshold **0.02** rather than legacy 0.10; the nonfiltered fit continues to use 0.10 | `dropen3/ui/actions.py` |
| Hysteresis presentation | The collaborator's enhanced font sizes, axes/legend and clamped intersection labels in both `HIS_ANG_DIA_FIT` and `HIS_ANG_DIA_FIT_FILTER` | `dropen3/ui/actions.py` |

The preexisting modular improvements remain intact: resizable child windows, no embedded logo/name banner in child content or binary previews, distinct instruction colors, global chart-type typography, and larger Drop Impact labels. The logo is retained as the application/window icon. Existing extra Spray plotting aliases remain available.

## Reversible comparison and important consequences

The Spray adjustments screen now defaults to checked **Global Droplet Tracking (Hungarian)**. Unchecking it activates the historical greedy matcher to compare the output of a fixed dataset. The checkbox is not a second definition of a measurement method; record which option was used for each analysis run.

**These changes are scientifically meaningful.** Hungarian association can modify IDs, individual trajectories, counts and derived charts. In filtered hysteresis analysis, a threshold change can classify advancing/static/receding intervals differently. A per-ID maximum diameter distribution is not numerically comparable to the older per-frame histogram. Do not treat automated unit tests as experimental validation. Validate against manually annotated videos and approved reference datasets before scientific publication.

## Technical validation

```powershell
py -3.12 -m pytest -q
py -m dropen3
```

The automated suite exercises global matching and unmatched IDs, numeric plot outputs for unique-ID histograms and trajectories, and the thresholds/annotations in the two Hysteresis branches. The immutable monolithic source and other scientific methods remain protected by their structural and differential tests.

Windows GUI behavior and scientific-video accuracy require validation on a real Windows environment with lab datasets. No Windows `.exe` is included in the patch.

## Credits and affiliations

The collaborator's monolith lists authors and a university but does not verify individuals' courses, current employers, professional affiliations or company relationships. The `CONTRIBUTOR_PROFILE_TEMPLATE.md` exists to request those details; none are fabricated or published in the app.
