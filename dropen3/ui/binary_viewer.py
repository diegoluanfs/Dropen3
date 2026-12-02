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
    from .tk_binary_viewer import TkBinaryViewer
    viewers = getattr(owner, '_binary_viewers', None)
    if viewers is None:
        viewers = owner._binary_viewers = {}
    viewer = viewers.get(name)
    if viewer is None or not viewer.is_open():
        viewer = TkBinaryViewer(owner, name, frame)
        viewers[name] = viewer
    viewer.show(frame)
