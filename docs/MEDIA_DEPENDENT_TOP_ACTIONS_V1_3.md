# Top toolbar media-availability gating (Dropen3 v1.3)

## Scope
The **Analysis Home**, **Analyze**, **Data Table**, and **Save Data** buttons
start disabled with a neutral grey background (`interface.media_action_disabled_color`
in `dropen3/assets/appearance.json`). **Home**, **Import**, **Edge Detection**,
**Save Image**, and the workflow selection menu are not changed by this patch.

The buttons become enabled only when `Import` or a workflow's file selector
accepts a supported, existing media file. Both video and still images are
supported because Static Angle works with image files. Merely selecting a
workflow, cancelling the file dialog, or having an old analysis table does not
enable the buttons when no media is loaded.

The four actions remain enabled while viewing either Home context, with or
without measurement rows. Reset (either `Reset` or `Reset Analysis`) clears
the accepted-media state and disables them again. Opening or closing the
Analyze options menu retains the existing red-open / blue-closed color behavior
while enabled; it stays grey when media is absent.

## Implementation
`LayoutMixin.setup_ui` retains references to the four buttons. UI state is
computed by `MediaHomeMixin._has_loaded_media` and applied by
`MediaHomeMixin._sync_media_action_buttons`. Import and method selection
already route accepted paths through `_remember_original_media`/
`_activate_analysis_source`, which trigger resynchronization. Reset routes
through `_reset_media_homes`, which also dismisses an open chart-selector menu.

This is a presentation and availability-control change only: no image or
scientific analysis equations, frame decoding methods, or exported results
have been modified.

## Verification
`python -m pytest -q` (including `tests/test_media_action_availability.py`).
Test the four controls in the Windows UI with: no media; cancelled Import;
Import video; selecting WLS from sidebar; Import static image; Reset.
