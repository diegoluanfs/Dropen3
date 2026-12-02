# Dropen3 v1.3 — Windows native GUI stability and zoom pan

## Reported issues

- Windows Python 3.12 intermittently aborts with `PyEval_RestoreThread` / GIL state error while the CustomTkinter event loop is running.
- The user cannot reliably pan a zoomed video image with the left mouse button.

## Scope and approach

1. Mouse callbacks on native OpenCV HighGUI windows now update mouse/zoom/pan state and **queue** GUI work. They do not directly call `cv2.imshow`, open a Tk file dialog, copy to the Windows clipboard, or invoke workflow point-selection callbacks while OpenCV is still dispatching the native event.
2. After `cv2.waitKeyEx` returns, the `FramePicker` drains those actions and redraws. This is the same thread that drives the existing selection workflow. Continuous drag events coalesce into one redraw. A left click without movement continues to register a measurement point; a drag pans at magnification above 1. Holding Shift while dragging continues to draw a ROI.
3. In the main Tk video pane, the hover magnifier is dismissed when the user begins a zoomed pan, so its overlay does not capture subsequent drag events.
4. Save Frame and Copy Frame retain their existing native-resolution export semantics. Previous/Next retains its existing stage-selection behavior. The binary-viewer toolbar remains present. No scientific calculation routine was modified.

## Validation and remaining uncertainty

Automated regression checks cover deferred native callback execution, mouse pan with no spurious measurement point, pixel preservation, and export queuing. The OpenCV selection and binary windows have also been opened in an Xvfb GUI smoke test. **A Linux virtual display is not proof that the Windows native GIL crash has been eliminated.**

## Windows validation checklist

Run from the project root in PowerShell:

```powershell
py -3.12 -m pytest -q
py -3.12 -X faulthandler -m dropen3
```

Open `Hysteresis > WLS (Pre-deposited Drop)`; zoom with a button or wheel; hold left mouse and drag in the image. The visible region should move. Click without dragging to place a point. Verify that Save Frame and Ctrl+C work without crashing or modifying analysis results. Repeat in the Binary Video window. If the native crash persists, capture the exact action and Python/OpenCV builds (`py -3.12 -c "import sys,cv2;print(sys.version);print(cv2.__version__)"`); a Windows-specific reproduction is required.

Keep the existing working version available until this patch passes the Windows smoke test. Do not build or distribute a new exe solely on the strength of the Linux tests.
