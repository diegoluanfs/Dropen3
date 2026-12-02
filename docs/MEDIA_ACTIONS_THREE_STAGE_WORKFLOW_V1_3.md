# Three-stage UI controls (v1.3)

| Action | No media | Valid media | Analysis started |
|---|---|---|---|
| Static Angle, Hysteresis, Drop Impact, Information & Guidelines, Import | enabled | enabled | enabled |
| Home, Edge Detection, Save Image, top Reset | disabled | enabled | enabled |
| Playback, frame navigation, zoom, Fit, hover magnifier and frame/pan sliders | disabled | enabled | enabled |
| Start Analysis, bottom Reset | disabled | enabled | enabled |
| Analysis Home, Analyze, Data Table, Save Data | disabled | disabled | enabled |
| Pause Analysis, Restart Analysis | disabled | disabled | enabled |

Disabled buttons have a grey background and hover. Only valid media accepted through Import or a method selector unlocks stage 1. Selecting a method or cancelling a dialog does not unlock stage 2. After a successful method run or Start Analysis, stage 2 persists when paused or completed. Importing a **different** media file or resetting the program returns to stage 1 or stage 0 respectively. Analyzing an image can unlock stage 2 when a measurement is actually recorded. Analysis Home and source Home stay independent.

The state is managed by `MediaHomeMixin._sync_media_action_buttons`; `_analysis_has_started` does not reuse the runtime's `analysis_active` flag (which toggles during pause). The sidebar delegates successful initiation to `_run_selected_method`. These are presentation/availability changes; no scientific equations were touched.
