"""Bounded HighGUI preview for frame and baseline selection.

Presentation only: callbacks receive coordinates in the original image, never
in a resized preview. The calling workflow retains ownership of its frames.
"""
import cv2
import numpy as np

from .view_geometry import ZOOM_STEP, next_zoom, viewport_transform, render_pixels
from .guidance import guidance_height, draw_guidance


class FramePicker:
    def __init__(self, owner, name, instructions=()):
        self.name = name
        self.width = min(1200, max(200, owner.winfo_screenwidth() - 100))
        self.height = min(800, max(200, owner.winfo_screenheight() - 180))
        self.instructions = tuple(instructions)
        self.status = ""
        self.header = guidance_height(self.width, self.instructions, self.height)
        self.zoom = 1.0
        self.pan = (0.5, 0.5)
        self.frame = None
        self.transform = None
        self.callback = None
        self.clip_drag = False
        cv2.namedWindow(name, cv2.WINDOW_AUTOSIZE)
        cv2.setMouseCallback(name, self._mouse)

    def set_callback(self, callback, *, clip_drag=False):
        self.callback = callback
        self.clip_drag = clip_drag

    def set_status(self, status):
        self.status = status

    def show(self, frame):
        self.frame = frame
        self._render()

    def _render(self, anchor=None):
        if self.frame is None:
            return
        h, w = self.frame.shape[:2]
        self.transform, self.pan = viewport_transform(w, h, self.width, self.height - self.header,
                                                       self.zoom, self.pan, anchor=anchor)
        preview = render_pixels(self.frame, self.transform)
        canvas = np.zeros((self.height, self.width, 3), dtype=self.frame.dtype)
        dx, dy, dw, dh = self.transform.display
        canvas[self.header+dy:self.header+dy+dh, dx:dx+dw] = preview
        if self.header:
            draw_guidance(canvas, self.instructions, self.status)
        cv2.imshow(self.name, canvas)

    def _mouse(self, event, x, y, flags, param):
        if self.transform is None:
            return
        # Header clicks never select measurement points. A drag that starts
        # in the image may end outside it and is clipped by the ROI handler.
        if y < self.header and not (self.clip_drag and event in (cv2.EVENT_MOUSEMOVE, cv2.EVENT_LBUTTONUP)):
            return
        y -= self.header
        pixel = self.transform.pixel(x, y)
        if event == cv2.EVENT_MOUSEWHEEL:
            if pixel is None:
                return
            # HighGUI uses the signed high word of flags on Win32/GTK.
            delta = (flags >> 16) & 0xffff
            if delta >= 0x8000:
                delta -= 0x10000
            if delta:
                self.zoom = next_zoom(self.zoom, ZOOM_STEP if delta > 0 else 1 / ZOOM_STEP)
                self._render((*pixel, x, y))
            return
        if pixel is None and self.clip_drag and event in (cv2.EVENT_MOUSEMOVE, cv2.EVENT_LBUTTONUP):
            pixel = self.transform.pixel(x, y, clip=True)
        if self.callback is not None and pixel is not None:
            self.callback(event, *pixel, flags, param)

    def wait_key(self, delay=0):
        """Keep full codes; F restores the full frame. Closed window cancels."""
        while True:
            key = cv2.waitKeyEx(delay if delay else 30)
            try:
                visible = cv2.getWindowProperty(self.name, cv2.WND_PROP_VISIBLE)
            except cv2.error:
                return 27
            if visible < 1:
                return 27
            if key in (ord('f'), ord('F')):
                self.zoom = 1.0
                self.pan = (0.5, 0.5)
                self._render()
                if delay:
                    return -1
                continue
            if key != -1 or delay:
                return 13 if key == 10 else key

    def close(self):
        try:
            cv2.destroyWindow(self.name)
        except cv2.error:
            pass
