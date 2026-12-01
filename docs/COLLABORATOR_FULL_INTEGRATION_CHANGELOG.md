# Collaborator complete integration: changelog

Source: `Dropen3_new_2.py`. All content in this document is in English, including the user-facing terminology of the merged features.

## 1. Scientific behavior
- Enable globally optimal Hungarian droplet assignment by default, matching the collaborator implementation, with the original 45-pixel post-assignment cutoff.
- Keep the legacy greedy matcher available for controlled differential analysis.
- Apply the collaborator's filtered Hysteresis regime threshold (0.02); keep the separate nonfiltered fit threshold (0.10).
- Preserve all other baseline scientific algorithms and the archived monolithic reference.

## 2. Visualization
- Change secondary droplet time series to one line per persistent droplet ID.
- Change both secondary droplet histograms to count each ID once using its maximum observed positive diameter in millimeters.
- Port the collaborator's WLS/Hysteresis annotation clipping and font rules.
- Preserve standardized figure sizing and Drop Impact typography supplied by the preceding modular patch.

## 3. User interface
- Use the checked-by-default **Global Droplet Tracking (Hungarian)** control in the Spray adjustment panel.
- Keep resizable child windows and color-differentiated selection guidance.
- Keep the logo as a title-bar/application icon, without placing a content banner over analysis menus or binary imagery.

## 4. Deployment
1. Apply the ZIP in the root of the existing modular Dropen3 project, preserving relative folders.
2. Run `py -3.12 -m pytest -q`.
3. Open `py -m dropen3` and compare plots from known reference videos.
4. Generate the Windows executable only after Windows tests and dataset comparisons pass.

## 5. Validation boundary
Automated test success is not an experimental accuracy claim. Re-evaluate data produced with the previous tracking or filtered-fit settings before reporting results in a paper.
