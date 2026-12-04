# Masked panel — manual values and reset correction

Requires the Auto Defaults patch. Applies to both WLS and all three Drop Impact methods.

- Reset defaults refreshes the suggested values but retains the user's active Frame selection mode. When a regular sequence cannot fill six cells because of gaps, it suggests a smaller regular grid without switching modes. Target Times keeps its mode and selects available indices. Initial opening retains the previous automatic mode suggestion.
- Generate reads the current entry widgets and builds a new immutable selection. The requested decimal value in Target Times is retained in the badge; Actual is separately displayed when the nearest acquired frame has a distinguishably different timestamp. The preview lists target-to-frame mappings. Generated target suggestions use twelve significant digits rather than long repeating decimals; user-entered decimal precision is not silently replaced.
- The rounding policy (nearest, ties to even), frame indexing, FPS calibration, scientific algorithms, availability rules, ROI, overlays and export formats are unchanged. No unmeasured-frame fallback.
- GUI callback tests use lightweight widget doubles, not a Windows desktop. Run the complete project suite and visually verify both selection modes before publishing.

Run `py -3.12 apply_patch.py --check` and then `py -3.12 apply_patch.py` from the repository root (using the extracted script's path). The installer checks previous file hashes, backs up changed files in `.git/dropen3-patches`, and refuses unexpected local changes.
