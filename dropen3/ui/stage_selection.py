"""Reusable video selection steps with independent stage and frame navigation.

Previous/Next changes the configuration stage; A/D, arrows and the slider
change video frames. The returned points are always source-image coordinates.
"""

import cv2

from .frame_picker import FramePicker, SEEK_EVENT
from .guidance import BACKGROUND, FRAME_SELECT, BASE_AUTO, BASE_CONFIRM
from .navigation import frame_direction, step_index
from .stage_protocol import STAGE_NEXT, STAGE_PREVIOUS
from .roi_picker import select_guided_roi, PREVIOUS_STAGE


def select_video_setup(owner, cap, *, background=False, confirm_baseline=False,
                       scrub_baseline=False, extend_line=False, with_roi=False):
    """Return (index, selected_frame, baseline_frame, two_points, roi) or None.

    The last stage is analysis; Next on the final selection advances to it.
    Back from ROI returns to baseline. Back from baseline returns to frame.
    """
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total <= 0:
        return None
    index = 0
    selected_frame = baseline_frame = None
    points = []
    stage = 0
    count = 4 if with_roi else 3
    while True:
        if stage == 0:
            picker = FramePicker(owner, 'Config: Select Background' if background else 'Config WLS: Frame',
                                 BACKGROUND if background else FRAME_SELECT,
                                 stage_index=0, stage_count=count)
            try:
                while True:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, index)
                    ok, frame = cap.read()
                    if not ok:
                        raise ValueError('Unable to decode the selected video frame.')
                    picker.set_frame_position(index, total)
                    picker.set_status(f'Frame: {index}/{total-1} | Step 1/{count-1}')
                    picker.show(frame)
                    key = picker.wait_key()
                    if key == SEEK_EVENT:
                        index = picker.take_seek()
                    elif frame_direction(key):
                        index = step_index(index, total, frame_direction(key))
                    elif key in (13, STAGE_NEXT):
                        selected_frame = frame.copy()
                        baseline_frame = selected_frame.copy()
                        stage = 1
                        points = []
                        break
                    elif key == 27:
                        return None
            finally:
                picker.close()

        elif stage == 1:
            picker = FramePicker(owner, 'Config: Define Baseline' if background else 'Config WLS: Base',
                                 BASE_CONFIRM if confirm_baseline else BASE_AUTO,
                                 stage_index=1, stage_count=count)
            cached_index = None
            dirty = True

            def click(event, px, py, flags, param):
                nonlocal dirty
                if event == cv2.EVENT_LBUTTONDOWN and len(points) < 2:
                    points.append((px, py))
                    dirty = True

            picker.set_callback(click)
            try:
                while True:
                    if scrub_baseline and index != cached_index:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, index)
                        ok, baseline_frame = cap.read()
                        if not ok:
                            raise ValueError('Unable to decode the baseline frame.')
                        cached_index = index
                        dirty = True
                    if dirty:
                        overlay = baseline_frame.copy()
                        for point in points:
                            cv2.circle(overlay, point, 3, (0, 0, 255), -1)
                        if len(points) == 2:
                            x1, y1 = points[0]
                            x2, y2 = points[1]
                            if extend_line and x1 != x2:
                                slope = (y2-y1)/(x2-x1)
                                intercept = y1-slope*x1
                                width = overlay.shape[1]
                                p1 = (0, int(intercept))
                                p2 = (width-1, int(slope*(width-1)+intercept))
                            else:
                                p1, p2 = points
                            cv2.line(overlay, p1, p2, (0, 255, 255), 2)
                        if scrub_baseline:
                            picker.set_frame_position(index, total)
                        picker.set_stage_ready(len(points) == 2)
                        picker.set_status(f'Frame: {index}/{total-1} | Points: {len(points)}/2 | Step 2/{count-1}')
                        picker.show(overlay)
                        dirty = False
                    key = picker.wait_key(30)
                    if key == STAGE_PREVIOUS:
                        stage = 0
                        break
                    if key in (13, STAGE_NEXT) and len(points) == 2:
                        stage = 2 if with_roi else count-1
                        break
                    if key in (ord('r'), ord('R')):
                        points = []
                        dirty = True
                    if scrub_baseline:
                        if key == SEEK_EVENT:
                            new_index = picker.take_seek()
                        elif frame_direction(key):
                            new_index = step_index(index, total, frame_direction(key))
                        else:
                            new_index = index
                        if new_index != index:
                            index = new_index
                            points = []
                            dirty = True
                    if key == 27:
                        return None
            finally:
                picker.close()

        elif with_roi and stage == 2:
            roi = select_guided_roi(owner, 'Select the Region of Interest (ROI)', baseline_frame,
                                    stage_index=2, stage_count=count)
            if roi is PREVIOUS_STAGE:
                points = []  # Let the user redefine baseline after going back.
                stage = 1
                continue
            if roi == (0, 0, 0, 0):
                return None
            return index, selected_frame, baseline_frame, tuple(points), roi
        else:
            return index, selected_frame, baseline_frame, tuple(points), None
