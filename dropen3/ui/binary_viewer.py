"""Legacy HighGUI helper and Tk-safe live binary preview dispatch.

Interactive, resizable HighGUI diagnostic viewer for binary masks.

The toolbar is not written into source pixels. Navigation inspects a bounded
recent-frame history; the scientific processing loop always receives the
original mask and never the displayed/zoomed frame.
"""
from collections import deque

import cv2

from .frame_picker import FramePicker, SEEK_EVENT
from .navigation import frame_direction, step_index

MAX_HISTORY_BYTES = 64 * 1024 * 1024


class BinaryViewer:
    def __init__(self, owner, name, first_frame):
        self.name = name
        self.picker = FramePicker(owner, name, (
            'Binary Video: inspect the latest mask or a previous frame.',
            'Previous/Next, slider or A/D: frames | Zoom: wheel or buttons',
            'Left drag: pan when zoomed | Save Frame | Copy Frame: Ctrl+C',
        ), show_navigation=True)
        self.history = deque(maxlen=max(2, min(120, MAX_HISTORY_BYTES // max(1, first_frame.nbytes))))
        self.index = 0
        self.follow_latest = True
        self.last_frame_object = None

    def show(self, image):
        if image is None or not getattr(image, 'size', 0):
            return
        if image is not self.last_frame_object:
            self.last_frame_object = image
            was_full = len(self.history) == self.history.maxlen
            self.history.append(image.copy())
            if self.follow_latest:
                self.index = len(self.history) - 1
            elif was_full:
                self.index = max(0, self.index - 1)
        self._draw()
        key = self.picker.wait_key(1)
        if key == SEEK_EVENT:
            new_index = self.picker.take_seek()
        elif frame_direction(key):
            new_index = step_index(self.index, len(self.history), frame_direction(key))
        else:
            return
        if new_index is not None:
            self.index = new_index
            self.follow_latest = self.index == len(self.history) - 1
            self._draw()

    def _draw(self):
        if not self.history:
            return
        self.picker.set_frame_position(self.index, len(self.history))
        self.picker.set_status('Live' if self.follow_latest else 'History')
        self.picker.show(self.history[self.index])


def is_binary_preview_open(owner, name):
    """Query a Tk preview without entering the OpenCV native message pump."""
    viewer = getattr(owner, '_binary_viewers', {}).get(name)
    return bool(viewer is not None and viewer.is_open())


def close_binary_preview(owner, name):
    """Close one Tk diagnostic window; safe when already closed or not created."""
    viewer = getattr(owner, '_binary_viewers', {}).get(name)
    if viewer is not None:
        viewer.close()


def close_all_binary_previews(owner):
    """Release diagnostic windows before reimport, reset, or method change."""
    for viewer in tuple(getattr(owner, '_binary_viewers', {}).values()):
        viewer.close()


def show_binary_preview(owner, name, frame):
    """Present an unmodified binary mask without invoking OpenCV HighGUI.

    The old BinaryViewer is retained for backwards-compatible tests and
    manual experimentation, but production calls use only TkBinaryViewer.
    """
    if frame is None or not getattr(frame, 'size', 0):
        return
    flag = getattr(owner, 'show_binary_var', None)
    if flag is not None and callable(getattr(flag, 'get', None)) and not flag.get():
        # The X/Close action explicitly disabled Show Binary Video; an already
        # queued frame must not recreate the window until the user opts back in.
        return
    # Remember which binary mode belongs to this analysis. When the checkbox
    # is enabled again, reopen from the latest cached scientific mask rather
    # than creating a window at frame zero.
    owner._binary_last_preview_name = name
    from .tk_binary_viewer import TkBinaryViewer
    viewers = getattr(owner, '_binary_viewers', None)
    if viewers is None:
        viewers = owner._binary_viewers = {}
    # A media session owns ONE live binary diagnostic, regardless of the name
    # used by the previous method. Older Hysteresis/Impact window names must
    # never leave two binary windows visible at the same time.
    for obsolete_name, obsolete_viewer in tuple(viewers.items()):
        if obsolete_name != name:
            obsolete_viewer.close()
            viewers.pop(obsolete_name, None)
    viewer = viewers.get(name)
    if viewer is None or not viewer.is_open():
        viewer = TkBinaryViewer(owner, name, frame)
        viewers[name] = viewer
    # Preserve the decoded video frame identity; the binary history may skip
    # frames and is not interchangeable with the real video frame index.
    capture = (getattr(owner, 'cap_histerese', None)
               if getattr(owner, 'current_mode', None) == 'HIS'
               else getattr(owner, 'cap_vel', None))
    frame_id = None
    total_frames = 0
    if capture is not None:
        try:
            frame_id = int(capture.get(cv2.CAP_PROP_POS_FRAMES))
        except (AttributeError, ValueError, TypeError, cv2.error):
            pass
        try:
            total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        except (AttributeError, ValueError, TypeError, cv2.error):
            pass
    if frame_id is None or frame_id < 1:
        last_processed = getattr(owner, '_analysis_processed_frame_index', None)
        if last_processed is not None:
            frame_id = max(1, int(last_processed) + 1)
    if total_frames < 1:
        total_frames = int(getattr(owner, '_original_total_frames', 0) or 0)
    if frame_id is not None and frame_id >= 1:
        total_frames = max(total_frames, frame_id)
    set_total = getattr(viewer, 'set_total_frames', None)
    if callable(set_total):
        set_total(total_frames)
    set_frame = getattr(viewer, 'set_frame_index', None)
    if callable(set_frame):
        set_frame(frame_id)
    viewer.show(frame)
    if frame_id is not None and frame_id >= 1:
        previous_index = getattr(owner, '_analysis_processed_frame_index', None)
        owner._analysis_processed_frame_index = frame_id - 1
        sync = getattr(owner, '_sync_frame_controls', None)
        if (callable(sync) and previous_index != frame_id - 1
                and getattr(owner, '_binary_inspection_frame_index', None) is None):
            sync()


def on_binary_visibility_changed(owner):
    """Apply the Show Binary Video toggle immediately, including while paused.

    Reopening uses `ultimo_bin_img`, the last mask from the real scientific
    analysis, and `show_binary_preview` attaches its current decoder position.
    This never restarts, rewinds or reprocesses the source video.
    """
    flag = getattr(owner, 'show_binary_var', None)
    if flag is None or not callable(getattr(flag, 'get', None)):
        return
    if not flag.get():
        close_all_binary_previews(owner)
        return
    name = getattr(owner, '_binary_last_preview_name', None)
    mask = getattr(owner, 'ultimo_bin_img', None)
    if name and mask is not None and getattr(mask, 'size', 0):
        show_binary_preview(owner, name, mask)
