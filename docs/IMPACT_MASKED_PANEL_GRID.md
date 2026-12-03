# Drop Impact — Masked frames grid

Applies to Envelope-Diameter Method, Interfacial Baseline Method and Spray & Secondary Droplets through the existing Analyze action. Both WLS methods and static-image analyses are unchanged.

Choose a zero-based initial video frame, positive interval, rows and columns. The grid is filled in row-major order with exactly rows × columns frames (maximum 60, six columns). The original recording FPS must be entered explicitly, since a high-speed recording may have been exported as a 30 FPS playback file. The separate reference frame sets t = 0 ms; negative times are allowed. Target time is (frame − reference) × 1000 / recording FPS. The file FPS is shown only as information.

The full image is the default crop. The identical WLS badge renderer draws Target and Frame within each tile. PNG, TIFF, JPEG and PDF use the existing WLS save routine. A failed or unavailable frame aborts the panel rather than silently shifting labels. A change of media or analysis invalidates the form. The form is modeless, but generation itself remains synchronous.

Non-spray exports retain the existing Method 4 mask, including its existing cached geometry and fallback behavior; no scientific method is changed. Spray exports use the complete existing annotated PNG cache, including secondary droplets below the baseline. The annotations remain enabled as a group; individual overlay toggles would require separately stored geometry for all impact methods and are intentionally not inferred from colors or removed from flattened images.

The installer requires previous spray and WLS badge patches and checks source fingerprints before changing segmentation.py. The exact legacy scientific loop is copied from the checkout and its AST is compared before and after. It changes only the legacy export dialog/assembly and the handling of unavailable frames, not the measurement loops. Backups are under .git/dropen3-patches. No new options in Static Angle (single images).
