# Dropen3 v1.3 — Binary menu matches Config WLS: Frame

The continuous binary diagnostic windows (Impact and Hysteresis) now use the **same drawing primitives** as `Config WLS: Frame` for the top instruction band, dark toolbar, and bottom frame seek bar.

## Visual and command contract

- Shared `guidance.draw_guidance`, `selection_toolbar.toolbar_layout`, `selection_toolbar.draw_toolbar` and `selection_toolbar.draw_frame_slider` draw the menu; no near-match GUI widget theme or duplicated layout formulas.
- Toolbar actions begin in the same order as the WLS frame selector: **Previous**, **Next**, **Zoom +**, **Zoom -**, **Fit**, **Save Frame**, **Copy Frame**.
- **Live** (same green style as Confirm) and **Close** (same contrasting style as Cancel) replace stage-specific Confirm/Cancel, which cannot be applied to an ongoing analysis.
- The toolbar is visible at all times, including during movement and resizing. The former collapsing Controls/F2 switch is removed.
- The lower frame counter and clickable/draggable seek bar use the same drawing function as the WLS frame selector. In binary preview the seek range is the bounded **in-memory history**, not the entire source video. The slider and history cannot change the scientific result.
- The guide uses the `Config WLS: Frame` banner palette and context-specific English text.
- Only the **visual presentation and user interaction of the live binary window** change. The image/mask pixels and WLS/Impact/Hysteresis algorithms are not touched.
- Crucially: live binary windows continue to be **Tk-only**. Rendering the shared menu pixels uses OpenCV drawing on independent memory buffers, **not** `cv2.imshow`, `cv2.waitKeyEx`, `cv2.pollKey` or a HighGUI window/event loop.

## Validation

```powershell
py -3.12 -m pytest -q
py -3.12 -X faulthandler -m dropen3
```

Manually open a Hysteresis and an Impact binary diagnostic, inspect their top menu versus `Config WLS: Frame`, scrub history, zoom, return to Live, drag/resize both windows, and verify the original frames remain unchanged.

The automated UI tests run in a virtual X11 display. Native Windows/HiDPI appearance and repeated window dragging should be verified before producing a release executable.
