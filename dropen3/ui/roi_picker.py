"""Guided rectangular selection; return original-image OpenCV-style x/y/w/h."""
import cv2
from .frame_picker import FramePicker
from .guidance import ROI
from .stage_protocol import STAGE_PREVIOUS, STAGE_NEXT

PREVIOUS_STAGE = object()

EMPTY = (0, 0, 0, 0)


def roi_box(start, end):
    """Native drag convention: width/height are endpoint differences."""
    if start is None or end is None:
        return EMPTY
    x, y = min(start[0], end[0]), min(start[1], end[1])
    w, h = abs(end[0] - start[0]), abs(end[1] - start[1])
    return (x, y, w, h) if w and h else EMPTY


def select_guided_roi(owner, title, image, *, stage_index=None, stage_count=None):
    if stage_count is None:
        picker = FramePicker(owner, title, ROI)
    else:
        picker = FramePicker(owner, title, ROI, stage_index=stage_index, stage_count=stage_count)
    if stage_count is not None:
        picker.set_stage_ready(False)
    start = end = None
    dragging = False

    def render():
        preview = image.copy()
        x, y, w, h = roi_box(start, end)
        if w and h:
            cv2.rectangle(preview, (x, y), (x + w, y + h), (0, 255, 0), 1)
            cx, cy = x + w // 2, y + h // 2
            cv2.line(preview, (x, cy), (x + w, cy), (0, 255, 0), 1)
            cv2.line(preview, (cx, y), (cx, y + h), (0, 255, 0), 1)
            picker.set_status(f"ROI: x={x}, y={y}, width={w}, height={h} px")
        else:
            picker.set_status("No region selected")
        if stage_count is not None:
            picker.set_stage_ready(bool(w and h))
        picker.show(preview)

    def mouse(event, x, y, flags, param):
        nonlocal start, end, dragging
        if event == cv2.EVENT_LBUTTONDOWN:
            start = end = (x, y)
            dragging = True
        elif dragging and event in (cv2.EVENT_MOUSEMOVE, cv2.EVENT_LBUTTONUP):
            end = (x, y)
            if event == cv2.EVENT_LBUTTONUP:
                dragging = False
        else:
            return
        render()

    try:
        picker.set_callback(mouse, clip_drag=True)
        render()
        while True:
            key = picker.wait_key()
            if key == 27:
                return EMPTY
            if key == STAGE_PREVIOUS:
                return PREVIOUS_STAGE
            if key in (13, 32, STAGE_NEXT):
                return roi_box(start, end)
            if key in (ord('r'), ord('R')):
                start = end = None
                dragging = False
                render()
    finally:
        picker.close()
