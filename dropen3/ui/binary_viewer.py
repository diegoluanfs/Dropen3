"""Interactive, resizable HighGUI diagnostic viewer for binary masks.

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


def show_binary_preview(owner, name, frame):
    """Show an interactive binary window with bounded history and full toolbar."""
    if frame is None or not getattr(frame, 'size', 0):
        return
    state = getattr(owner, '_binary_viewers', None)
    if state is None:
        state = {}
        owner._binary_viewers = state
    viewer = state.get(name)
    if viewer is not None:
        try:
            if cv2.getWindowProperty(name, cv2.WND_PROP_VISIBLE) < 1:
                viewer = None
        except cv2.error:
            viewer = None
    if viewer is None:
        viewer = BinaryViewer(owner, name, frame)
        state[name] = viewer
    viewer.show(frame)
