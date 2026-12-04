# Frame number visibility

Advanced settings → Image labels → Show frame number is enabled by default in Generate Frames from Video and Generate Masked Frames Panel (both WLS variants and all three Drop Impact variants).

Unchecking removes only the Frame line from the in-image badge. Target and Actual (when different), selected source indices, annotations, ROI, output formats and analysis are unchanged. The badge automatically shrinks to fit its remaining lines. No persistent preference is written. Changing selection modes, modifying time inputs or toggling Advanced settings does not change this checkbox. Reset defaults explicitly restores it to enabled, preserving the active selection mode. Scientific overlay Select all / Clear all do not affect the frame-number checkbox.

The new optional keyword `show_frame_number=True` preserves existing renderer and label APIs by default. The setting is applied in the image compositor, not by modifying the underlying scientific results.

Install from the project root after applying the Simple Reset and Video Frames Panel patches. Run `python apply_patch.py --check` before installing. The installer backs up updated files inside `.git/dropen3-patches` and rejects unexpected local edits. It accepts the previously corrected final blank line in panel_frame_selection.py.

Run `python -m pytest tests/test_panel_frame_number.py tests/test_panel_manual_values.py tests/test_video_frames_panel.py -v` and then the full suite. The real CustomTkinter window test requires a display and CustomTkinter installed.
